"""
order: "계획대로 주문해 줘" — 계획서의 주문을 한 건씩, 다섯 걸음으로 처리한다.

  01 신호 확인    plan.py 가 만든 계획서 (종목·방향·수량·이유)
  02 위험 점검    guard.py 검문소 열 가지. 하나라도 FAIL 이면 여기서 끝 (BLOCKED)
  03 사용자 승인  텔레그램 버튼 또는 터미널 y/n. 거절·무응답이면 여기서 끝 (DECLINED)
  04 주문 접수    창구에 보내고 주문번호를 장부에 적는다 (SUBMITTED). 답이 없으면 다시 보내지 않는다 (UNKNOWN)
  05 체결 확인    창구에 체결을 물어 수량·가격을 장부에 적는다 (FILLED). 접수 ≠ 체결
  검산           장부 수량 = 창구 잔고 수량

실행
  python order.py              미리보기만 (아무것도 보내지 않음)
  python order.py --send       실제로 보냄. 건마다 승인을 묻는다
  python order.py --send --yes 승인을 묻지 않고 보냄 (자동 실행용. 검문소는 그대로 거친다)
  python order.py --reconcile  UNKNOWN 으로 남은 주문을 창구 잔고와 맞춰 본다
  날짜를 붙이면 그 날의 계획서로: python order.py 2026-09-28 --send
"""
from __future__ import annotations

import datetime as dt
import sys
import time
from typing import Callable

import guard
import notify
import plan as P
import rule as R
from broker import BrokerError, BrokerTimeout, get_broker, label
from ledger import Ledger

DONE = ("SUBMITTED", "FILLED", "UNKNOWN")


def _text(o: dict) -> str:
    side = "매수" if o["side"] == "BUY" else "매도"
    return (f"{o['name']}({o['symbol']}) {side} {o['qty']}주 × 약 {o['ref_price']:,.0f}원 = 약 {o['qty'] * o['ref_price']:,.0f}원\n"
            f"이유: {o['reason']}")


def execute(plan: dict, broker, ledger: Ledger, now: dt.datetime, approve: Callable[[str], bool],
            last_close: dict[str, float], send: bool = True, quiet: bool = False, verify_file: bool = True,
            last_bar: str | None = None, poll: int = 5, poll_gap: float = 2.0) -> list[dict]:
    say = (lambda *a: None) if quiet else print
    results = []
    last_bar = last_bar or plan.get("signal_date") or (plan["orders"][0]["signal_date"] if plan["orders"] else None)
    for o in plan["orders"]:
        key = ledger.order_key(o["date"], o["symbol"], o["side"])
        say(f"\n■ {_text(o)}")
        prev = ledger.get_order(key)
        if prev is not None and prev["status"] in DONE:
            say(f"  이미 처리된 주문입니다: {prev['status']} (주문번호 {prev['order_no'] or '미확인'}). 다시 내지 않습니다.")
            if prev["status"] == "UNKNOWN":
                say("  → python order.py --reconcile 로 창구 잔고와 맞춰 보세요.")
            results.append({"key": key, "status": prev["status"], "skipped": True})
            continue

        checks = guard.check(o, broker, ledger, now, last_bar, last_close.get(o["symbol"]), verify_file)   # 02 위험 점검
        if not quiet:
            guard.show(checks)
        if not guard.passed(checks):
            why = " / ".join(f"{n}: {d}" for n, ok, d in checks if not ok)
            if send:
                ledger.upsert_order(o, "BLOCKED", broker=broker.name, note=why)
            say("  → 검문소에서 막혔습니다. 주문하지 않습니다.")
            results.append({"key": key, "status": "BLOCKED", "why": why})
            continue
        if not send:
            say("  → 미리보기입니다. 검문소 통과. 실제로 보내려면 --send")
            results.append({"key": key, "status": "PREVIEW"})
            continue

        if not approve("[주문 승인 요청]\n" + _text(o)):                                             # 03 사용자 승인
            ledger.upsert_order(o, "DECLINED", broker=broker.name, note="승인 거절 또는 무응답")
            say("  → 승인하지 않아 주문하지 않습니다.")
            results.append({"key": key, "status": "DECLINED"})
            continue

        try:                                                                                        # 04 주문 접수
            order_no = broker.send(o["side"], o["symbol"], o["qty"])
        except BrokerTimeout as e:
            ledger.upsert_order(o, "UNKNOWN", broker=broker.name, note=f"{e} · 접수 여부 미확인, 재주문 금지")
            say("  → 창구가 답하지 않았습니다. 접수됐을 수 있으므로 다시 보내지 않습니다 (UNKNOWN).")
            results.append({"key": key, "status": "UNKNOWN"})
            continue
        except BrokerError as e:
            ledger.upsert_order(o, "FAILED", broker=broker.name, note=str(e))
            say(f"  → 주문 실패: {e}")
            results.append({"key": key, "status": "FAILED", "why": str(e)})
            continue
        ledger.upsert_order(o, "SUBMITTED", broker=broker.name, order_no=order_no, note="")   # 앞 시도의 메모(거절 등)는 지운다
        say(f"  접수: 주문번호 {order_no}")

        st = {"status": "SUBMITTED"}                                                                # 05 체결 확인
        for i in range(poll):
            st = broker.status(order_no, o["symbol"])
            if st["status"] == "FILLED":
                break
            if i < poll - 1:
                time.sleep(poll_gap)
        if st["status"] == "FILLED":
            ledger.upsert_order(o, "FILLED", fill_qty=st["fill_qty"], fill_price=st["fill_price"], fee=st["fee"], tax=st["tax"], note="")
            say(f"  체결: {st['fill_qty']}주 @ {st['fill_price']:,.0f}원 (수수료 {st['fee']:,.0f} · 세금 {st['tax']:,.0f})")
        else:
            ledger.upsert_order(o, "SUBMITTED", note=f"체결 미확인({st['status']}, 체결 {st.get('fill_qty', 0)}주) · 나중에 --reconcile")
            say(f"  접수는 됐지만 아직 체결을 확인하지 못했습니다 ({st['status']}). 나중에 python order.py --reconcile")
        results.append({"key": key, "status": st["status"], "order_no": order_no, **{k: st.get(k) for k in ("fill_qty", "fill_price")}})
    return results


def reconcile(broker, ledger: Ledger, quiet: bool = False) -> int:
    """SUBMITTED·UNKNOWN 주문을 창구에 다시 물어 본다. 주문번호가 없으면 잔고 차이로 판단한다."""
    say = (lambda *a: None) if quiet else print
    fixed = 0
    held = broker.positions()
    for r in [x for x in ledger.orders() if x["status"] in ("SUBMITTED", "UNKNOWN")]:
        o = dict(r)
        if r["order_no"]:
            st = broker.status(r["order_no"], r["symbol"])
            if st["status"] == "FILLED":
                ledger.upsert_order(o, "FILLED", fill_qty=st["fill_qty"], fill_price=st["fill_price"], fee=st["fee"], tax=st["tax"], note="재확인으로 체결 확인")
                say(f"  {r['key']}  체결 확인 {st['fill_qty']}주 @ {st['fill_price']:,.0f}"); fixed += 1
            else:
                say(f"  {r['key']}  아직 {st['status']}")
            continue
        gap = held.get(r["symbol"], 0) - ledger.position(r["symbol"])
        want = r["qty"] if r["side"] == "BUY" else -r["qty"]
        if gap == want:
            import cost
            import settings
            px = cost.fill_price(r["side"], r["ref_price"])
            fee = r["qty"] * px * settings.FEE_RATE
            ledger.upsert_order(o, "FILLED", fill_qty=r["qty"], fill_price=px, fee=fee,
                                note="주문번호 없이 잔고 차이로 체결 확인 · 체결가는 추정값, 창구 내역으로 고칠 것")
            say(f"  {r['key']}  잔고가 {gap:+d}주 달라져 있음 → 체결된 것으로 기록 (체결가는 추정)"); fixed += 1
        elif gap == 0:
            ledger.upsert_order(o, "FAILED", note="창구 잔고에 변화 없음 → 접수되지 않은 것으로 기록")
            say(f"  {r['key']}  잔고 변화 없음 → 접수 안 된 것으로 기록. 필요하면 내일 계획에서 다시 판단"); fixed += 1
        else:
            say(f"  {r['key']}  잔고 차이 {gap:+d}주가 주문 {want:+d}주와 달라 사람이 확인해야 합니다")
    return fixed


def book_check(broker, ledger: Ledger) -> tuple[bool, str]:
    held = broker.positions()
    diff = [f"{c} 장부 {ledger.position(c)} ≠ 잔고 {held.get(c, 0)}" for c in R.load_watchlist() if ledger.position(c) != held.get(c, 0)]
    return (not diff), ("장부 = 잔고" if not diff else " / ".join(diff))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    now = dt.datetime.now()
    today = args[0] if args else now.date().isoformat()
    if args:                                            # 날짜를 주면 그 날 09:05 라고 친다 (연습용)
        now = dt.datetime.combine(dt.date.fromisoformat(today), dt.time(9, 5))
        import broker as BR
        import settings
        if settings.ORDER_BROKER not in BR.LOCAL and "--send" in flags:
            sys.exit("지난 날짜로 하는 연습 주문은 내 컴퓨터 안의 창구(ORDER_BROKER=paper 또는 fakelive)에서만 보냅니다.")
    broker, ledger = get_broker(as_of=today if args else None), Ledger()
    if "--yes" in flags and not broker.is_mock:            # 실전에서는 승인을 건너뛰지 않는다
        sys.exit("실전 창구에서는 --yes(승인 건너뛰기)를 쓸 수 없습니다. 주문마다 사람이 승인합니다 (텔레그램 버튼이나 화면의 버튼).")

    if "--reconcile" in flags:
        print(f"═══ order --reconcile · 창구 {label(broker.name, broker.is_mock)}")
        n = reconcile(broker, ledger)
        ok, msg = book_check(broker, ledger)
        print(f"\n정리 {n}건 · 검산 {msg} ... {'OK' if ok else 'FAIL'}")
        sys.exit(0 if ok else 1)

    send = "--send" in flags
    plan = P.make_plan(today, broker, ledger)
    P.show(plan)
    prices = R.load_prices()
    seen = prices[prices["date"] < today]
    last_close = {c: float(g["close"].iloc[-1]) for c, g in seen.groupby("symbol")}
    print(f"\n═══ order · {'실제 전송' if send else '미리보기'} · 창구 {label(broker.name, broker.is_mock)} · {now:%Y-%m-%d %H:%M}")
    if not plan["orders"]:
        print("  낼 주문이 없습니다.")
    approve = (lambda t: True) if "--yes" in flags else notify.ask
    results = execute(plan, broker, ledger, now, approve, last_close, send=send, last_bar=plan["signal_date"])
    ok, msg = book_check(broker, ledger)
    print(f"\n■ 검산\n  {msg} ... {'OK' if ok else 'FAIL'}")
    bad = [r for r in results if r["status"] in ("FAILED", "UNKNOWN")]
    print("RESULT:", "ALL OK" if ok and not bad else "FAIL")
    sys.exit(0 if ok and not bad else 1)


if __name__ == "__main__":
    main()
