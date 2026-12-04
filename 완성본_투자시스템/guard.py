"""
guard: 주문 전 검문소. 열 가지(실전 창구에서는 열한 가지)를 묻고, 하나라도 FAIL 이면 그 주문은 나가지 않는다.

  [1] STOP      비상 정지 파일(STOP)이 없는가
  [2] MOCK      모의 창구인가. 실전 창구라면 실전 스위치(.env 세 줄: LIVE_TRADING · LIVE_MAX_ORDER_KRW · LIVE_MAX_DAILY_LOSS_KRW)가 켜져 있는가
  [3] DATA      일봉이 오래되지 않았고, prices.csv 의 지문이 manifest.json 과 같은가
  [4] TIME      평일 장 시간인가
  [5] BOOK      장부 수량과 창구 잔고가 같은가
  [6] ONCE      오늘 이 종목·이 방향으로 이미 주문하지 않았는가
  [7] COUNT     오늘 주문 건수가 한도 안인가                      (매수만)
  [8] SIZE      한 건 금액이 한도 안인가                          (매수만)
  [9] FUNDS     살 돈 / 팔 주식이 있는가
 [10] PRICE     지금 가격이 어제 종가에서 너무 벗어나지 않았는가   (매수만)
 [11] LOSS      오늘 잃은 돈이 하루 손실 한도 안인가               (실전 창구 · 매수만. 모의 창구에서는 이 줄이 없다)

7·8·10번은 사는 주문에만 건다. 파는 주문은 위험을 줄이는 주문이라 한도로 막지 않는다.
(실제로 3년치 리허설에서 금액 한도가 손절 매도를 14거래일 동안 막은 적이 있어 이렇게 고쳤다.)

한도는 settings.py (.env 로 바꿈). 멈추고 싶으면 폴더에 STOP 이라는 빈 파일을 만든다.

실행  python guard.py           지금 상태 점검 (주문 없이 1~5번)
      python guard.py --drill   사고 훈련: 일부러 잘못된 상황 열 가지를 넣어 막히는지 확인
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys

import settings

Check = tuple[str, bool, str]


def _pad(s: str, width: int) -> str:
    return s + " " * max(0, width - sum(2 if ord(ch) > 0x2E80 else 1 for ch in s))     # 한글은 두 칸


def _label(broker) -> str:
    """보여 주는 창구 이름 (broker.label 그대로)"""
    from broker import label
    return label(broker.name, getattr(broker, "is_mock", None))


def data_checks(last_bar: str, today: str, verify_file: bool = True) -> Check:
    age = (dt.date.fromisoformat(today) - dt.date.fromisoformat(last_bar)).days
    if age > settings.MAX_DATA_AGE_DAYS:
        return "DATA", False, f"마지막 일봉 {last_bar} 이 {age}일 전 (한도 {settings.MAX_DATA_AGE_DAYS}일)"
    if verify_file:
        csv, man = settings.ROOT / "prices.csv", settings.ROOT / "manifest.json"
        if not (csv.exists() and man.exists()):
            return "DATA", False, "prices.csv 또는 manifest.json 없음"
        m = json.loads(man.read_text(encoding="utf-8"))
        sha = hashlib.sha256(csv.read_bytes()).hexdigest()[:16]
        if sha != m.get("csv_sha256"):
            return "DATA", False, f"prices.csv 지문 {sha} ≠ manifest {m.get('csv_sha256')} (수집 뒤 누가 표를 고침)"
        bad = [c for c, s in m.get("symbols", {}).items() if s.get("status") != "OK"]
        if bad:
            return "DATA", False, f"수집 점검 FAIL 종목 {bad}"
    return "DATA", True, f"마지막 일봉 {last_bar} ({age}일 전) · 지문 일치"


def mode_check(broker) -> Check:
    """[2] 모의 창구면 통과. 실전 창구면 실전 스위치의 세 줄이 다 있어야 통과."""
    if getattr(broker, "is_mock", False):
        return "MOCK", True, f"창구 {_label(broker)}"
    if not settings.LIVE_TRADING:
        return "MOCK", False, f"창구 {_label(broker)} 는 실전 창구 · 실전 스위치 꺼짐 (.env 에 LIVE_TRADING=yes 없음)"
    missing = [n for n, v in (("LIVE_MAX_ORDER_KRW", settings.LIVE_MAX_ORDER_KRW),
                              ("LIVE_MAX_DAILY_LOSS_KRW", settings.LIVE_MAX_DAILY_LOSS_KRW)) if v <= 0]
    if missing:
        return "MOCK", False, f"창구 {_label(broker)} 는 실전 창구 · 한도가 비어 있음 ({', '.join(missing)})"
    return "MOCK", True, (f"창구 {_label(broker)} · 스위치 켬 · 한 건 한도 {settings.LIVE_MAX_ORDER_KRW:,}원"
                          f" · 하루 손실 한도 {settings.LIVE_MAX_DAILY_LOSS_KRW:,}원")


def loss_check(broker, ledger, today: str) -> Check:
    """[11] 실전 창구에서만: 어제 저녁 자산(장부) − 지금 자산(창구) 이 하루 손실 한도보다 작은가"""
    now_total = broker.cash() + sum(q * broker.price(c) for c, q in broker.positions().items())
    before = ledger.last_equity(today)
    if before is None:
        return "LOSS", True, f"어제 저녁 자산 기록 없음 → 오늘 손실 0원으로 봄 (지금 {now_total:,.0f}원)"
    loss = before - now_total
    return "LOSS", loss < settings.LIVE_MAX_DAILY_LOSS_KRW, (f"오늘 {'손실' if loss > 0 else '이익'} {abs(loss):,.0f}원"
                                                             f" (하루 손실 한도 {settings.LIVE_MAX_DAILY_LOSS_KRW:,}원)")


def check(order: dict | None, broker, ledger, now: dt.datetime, last_bar: str, last_close: float | None = None,
          verify_file: bool = True) -> list[Check]:
    """order 가 None 이면 주문과 무관한 1~5번만 본다."""
    today, out = now.date().isoformat(), []
    out.append(("STOP", not settings.STOP_FILE.exists(), "STOP 파일 없음" if not settings.STOP_FILE.exists() else "STOP 파일 있음 → 전부 정지"))
    out.append(mode_check(broker))
    out.append(data_checks(last_bar, today, verify_file))
    hhmm, weekday = now.strftime("%H:%M"), now.weekday() < 5
    out.append(("TIME", weekday and settings.MARKET_OPEN <= hhmm <= settings.MARKET_CLOSE,
                f"{'평일' if weekday else '주말'} {hhmm} (주문 가능 {settings.MARKET_OPEN}~{settings.MARKET_CLOSE})"))
    held = broker.positions()
    import rule as R
    diff = [f"{c} 장부 {ledger.position(c)} ≠ 잔고 {held.get(c, 0)}" for c in R.load_watchlist() if ledger.position(c) != held.get(c, 0)]
    out.append(("BOOK", not diff, "장부 = 잔고" if not diff else " / ".join(diff)))
    if order is None:
        return out

    prev = ledger.get_order(ledger.order_key(order["date"], order["symbol"], order["side"]))
    dup = prev is not None and prev["status"] in ("SUBMITTED", "FILLED", "UNKNOWN")
    out.append(("ONCE", not dup, "오늘 첫 주문" if not dup else f"이미 {prev['status']} (주문번호 {prev['order_no'] or '미확인'}) → 다시 내지 않음"))
    selling = order["side"] == "SELL"            # 파는 주문은 위험을 줄이는 주문이다. 한도(7·8·10번)로 막지 않는다.
    n = ledger.sent_today(today)
    amount = order["qty"] * order["ref_price"]
    if selling:
        have = held.get(order["symbol"], 0)
        out.append(("COUNT", True, f"오늘 {n}건 · 매도는 건수 한도로 막지 않음"))
        out.append(("SIZE", order["qty"] > 0, f"{order['qty']}주 × {order['ref_price']:,.0f} = {amount:,.0f}원 · 매도는 금액 한도로 막지 않음"))
        out.append(("FUNDS", order["qty"] <= have, f"매도 {order['qty']}주 / 보유 {have}주"))
        out.append(("PRICE", True, "매도는 가격 폭으로 막지 않음 (급락한 날 손절이 막히면 안 된다)"))
        if not getattr(broker, "is_mock", False):
            out.append(("LOSS", True, "매도는 손실 한도로 막지 않음"))
        return out
    out.append(("COUNT", n < settings.MAX_ORDERS_PER_DAY, f"오늘 {n}건 (한도 {settings.MAX_ORDERS_PER_DAY}건)"))
    out.append(("SIZE", 0 < amount <= settings.MAX_ORDER_KRW and order["qty"] > 0,
                f"{order['qty']}주 × {order['ref_price']:,.0f} = {amount:,.0f}원 (한도 {settings.MAX_ORDER_KRW:,}원)"))
    cash = broker.cash()
    out.append(("FUNDS", amount * (1 + settings.FEE_RATE + settings.SLIPPAGE) <= cash, f"필요 약 {amount:,.0f}원 / 현금 {cash:,.0f}원"))
    if last_close:
        gap = order["ref_price"] / last_close - 1
        out.append(("PRICE", abs(gap) <= settings.PRICE_BAND, f"지금 {order['ref_price']:,.0f} = 어제 종가 {last_close:,.0f} 대비 {gap:+.1%} (허용 ±{settings.PRICE_BAND:.0%})"))
    else:
        out.append(("PRICE", False, "어제 종가를 모름"))
    if not getattr(broker, "is_mock", False):
        out.append(loss_check(broker, ledger, today))
    return out


def passed(checks: list[Check]) -> bool:
    return all(ok for _, ok, _ in checks)


def show(checks: list[Check]) -> None:
    for i, (name, ok, detail) in enumerate(checks, 1):
        print(f"  [{i:>2}] {name:<6} {'OK  ' if ok else 'FAIL'} {detail}")


# ── 사고 훈련 ───────────────────────────────────────────────
def drill() -> bool:
    """일부러 잘못된 상황을 넣는다. 기대: 전부 '막힘'. 진짜 계좌·장부는 건드리지 않는다."""
    import shutil
    import tempfile
    from pathlib import Path

    import order as O
    import rule as R
    from broker import BrokerTimeout, PaperBroker
    from ledger import Ledger

    tmp = Path(tempfile.mkdtemp(prefix="drill_"))
    prices, names = R.load_prices(), R.load_watchlist()
    code, name = next(iter(names.items()))
    g = prices[prices["symbol"] == code]
    last_bar, last_close = g["date"].iloc[-1], float(g["close"].iloc[-1])
    day = dt.date.fromisoformat(last_bar) + dt.timedelta(days=1)
    while day.weekday() >= 5:
        day += dt.timedelta(days=1)
    now = dt.datetime.combine(day, dt.time(9, 5))
    today = day.isoformat()

    def fresh(tag):
        return PaperBroker(tmp / f"{tag}.json", price_fn=lambda c: last_close), Ledger(tmp / f"{tag}.sqlite")

    def order(qty=5, px=last_close, side="BUY"):
        return {"date": today, "symbol": code, "name": name, "side": side, "qty": qty, "ref_price": px,
                "amount": qty * px, "reason": "훈련", "signal_date": last_bar}

    def blocked_by(checks, name):
        return any(n == name and not ok for n, ok, _ in checks)

    results = []
    print(f"═══ 사고 훈련 · {name}({code}) · 가상의 {today} 09:05 · 임시 폴더에서만 진행")

    b, l = fresh("a")
    results.append(("정상 주문 5주 → 통과해야 함", passed(check(order(), b, l, now, last_bar, last_close, False))))

    b, l = fresh("b")
    O.execute({"date": today, "orders": [order()]}, b, l, now, approve=lambda t: True, last_close={code: last_close}, quiet=True, verify_file=False)
    results.append(("같은 주문을 한 번 더 → ONCE 에서 막힘", blocked_by(check(order(), b, l, now, last_bar, last_close, False), "ONCE")))

    b, l = fresh("c")
    results.append(("수량에 0 을 두 개 더 붙임(500주) → SIZE 에서 막힘", blocked_by(check(order(qty=500), b, l, now, last_bar, last_close, False), "SIZE")))

    b, l = fresh("d")
    results.append(("없는 주식 5주 매도 → FUNDS 에서 막힘", blocked_by(check(order(side="SELL"), b, l, now, last_bar, last_close, False), "FUNDS")))

    b, l = fresh("d2")
    O.execute({"date": today, "orders": [order(qty=40)]}, b, l, now, approve=lambda t: True, last_close={code: last_close}, quiet=True, verify_file=False)
    nxt = now + dt.timedelta(days=1)
    big_sell = {**order(qty=40, px=last_close * 3, side="SELL"), "date": nxt.date().isoformat()}
    results.append(("한도보다 큰 금액의 손절 매도 → 막히지 않아야 함", passed(check(big_sell, b, l, nxt, last_bar, last_close, False))))

    b, l = fresh("e")
    results.append(("가격이 어제의 절반으로 들어옴 → PRICE 에서 막힘", blocked_by(check(order(px=last_close * 0.5), b, l, now, last_bar, last_close, False), "PRICE")))

    b, l = fresh("f")
    results.append(("일요일 새벽 3시에 실행 → TIME 에서 막힘",
                    blocked_by(check(order(), b, l, dt.datetime.combine(day + dt.timedelta(days=(6 - day.weekday())), dt.time(3, 0)), last_bar, last_close, False), "TIME")))

    b, l = fresh("g")
    late = dt.datetime.combine(day + dt.timedelta(days=30), dt.time(9, 5))
    results.append(("일봉이 한 달째 그대로 → DATA 에서 막힘", blocked_by(check(order(), b, l, late, last_bar, last_close, False), "DATA")))

    b, l = fresh("h")
    real_stop, settings.STOP_FILE = settings.STOP_FILE, tmp / "STOP"      # 진짜 STOP 파일은 건드리지 않는다
    settings.STOP_FILE.touch()
    try:
        results.append(("STOP 파일을 만듦 → STOP 에서 막힘", blocked_by(check(order(), b, l, now, last_bar, last_close, False), "STOP")))
    finally:
        settings.STOP_FILE = real_stop

    # 응답 없음: 창구가 주문을 받고도 답을 안 준 상황 → 다시 보내지 않고 UNKNOWN 으로 남기는가
    b, l = fresh("i")
    real_send, sent = b.send, []

    def silent_send(side, c, qty):
        sent.append(real_send(side, c, qty))                 # 실제로는 접수됐지만
        raise BrokerTimeout("응답 없음")                      # 답은 못 받았다

    b.send = silent_send
    plan = {"date": today, "orders": [order()]}
    O.execute(plan, b, l, now, approve=lambda t: True, last_close={code: last_close}, quiet=True, verify_file=False)
    O.execute(plan, b, l, now, approve=lambda t: True, last_close={code: last_close}, quiet=True, verify_file=False)   # 한 번 더 실행해도
    row = l.get_order(l.order_key(today, code, "BUY"))
    results.append(("주문 응답이 안 옴 → UNKNOWN 으로 남기고 재주문 안 함", row["status"] == "UNKNOWN" and len(sent) == 1 and b.positions().get(code) == 5))

    print()
    for i, (what, ok) in enumerate(results, 1):
        print(f"  훈련 {i}  {_pad(what, 56)} ... {'OK' if ok else 'FAIL'}")
    shutil.rmtree(tmp, ignore_errors=True)
    return all(ok for _, ok in results)


if __name__ == "__main__":
    if "--drill" in sys.argv:
        ok = drill()
    else:
        import rule as R
        from broker import get_broker
        from ledger import Ledger
        now = dt.datetime.now()
        last_bar = R.load_prices()["date"].max()
        print(f"═══ guard · {now:%Y-%m-%d %H:%M} · 주문 없이 기본 다섯 가지만")
        checks = check(None, get_broker(), Ledger(), now, last_bar)
        show(checks)
        ok = passed(checks)
    print("RESULT:", "ALL OK" if ok else "FAIL")
    sys.exit(0 if ok else 1)
