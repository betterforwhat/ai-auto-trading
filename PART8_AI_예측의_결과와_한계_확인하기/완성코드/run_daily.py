"""
run_daily: 하루 한 번, 사람이 하던 순서를 그대로 돈다. 중간에 하나라도 어긋나면 거기서 멈추고 알린다.

  1 정지 확인   STOP 파일이 있으면 아무것도 하지 않는다
  2 일봉 받기   collect2.py (받기 → 점검 → 저장 → manifest). --no-collect 로 건너뜀
  3 계획       plan.py  (어제까지의 일봉으로 규칙 판단)
  4 알림       새 신호만 한 번씩 보낸다 (같은 신호를 세 번 돌려도 알림은 한 건)
  5 주문       order.py (검문소 → 승인 → 접수 → 체결 확인)
  6 맞춰 보기  접수·미확인 주문 재확인, 장부 = 잔고
  7 기록       오늘의 자산을 장부에 남기고 요약을 보낸다
  끝           잘 끝났든 멈췄든 오늘의 점검표(daily_check.py)를 한 번 보낸다

실행
  python run_daily.py                평일 09:05 에 돌린다고 가정한 기본 실행 (승인을 묻는다)
  python run_daily.py --yes          승인 없이 (자동 실행용. 검문소는 그대로)
  python run_daily.py --dry          주문은 미리보기만
  python run_daily.py --no-collect   일봉 받기를 건너뜀 (연습·오프라인)
  python run_daily.py 2026-09-28 --no-collect --yes   지난 날짜로 연습 (연습 계좌에서만)
"""
from __future__ import annotations

import datetime as dt
import subprocess
import sys
import traceback

import daily_check
import notify
import order as O
import plan as P
import rule as R
import settings
from broker import get_broker, label
from ledger import Ledger


def snapshot(broker, ledger: Ledger, names: dict, date: str) -> tuple[float, float]:
    """이 시스템 몫의 자산: 종목 칸마다 남은 현금 + 들고 있는 주식의 지금 값 (장부 기준)"""
    slot = settings.SEED // len(names)
    cash = sum(ledger.slot_cash(c, slot) for c in names)
    stock = sum(ledger.position(c) * broker.price(c) for c in names if ledger.position(c))
    ledger.save_equity(date, cash, stock)
    return cash, stock


def main() -> int:
    """하루 루틴을 돌리고, 잘 끝났든 멈췄든 마지막에 오늘의 점검표를 한 번 보낸다."""
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    try:
        return routine()
    finally:
        print()
        if args:                                          # 지난 날짜 연습이면 그날 09:05 로 친 점검표
            daily_check.report(args[0], dt.datetime.combine(dt.date.fromisoformat(args[0]), dt.time(9, 5)))
        else:
            daily_check.report()


def routine() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    now = dt.datetime.now()
    today = args[0] if args else now.date().isoformat()
    practice = bool(args)
    if practice:
        now = dt.datetime.combine(dt.date.fromisoformat(today), dt.time(9, 5))
        if settings.ORDER_BROKER != "paper":
            print("지난 날짜 연습은 연습 계좌(.env 의 ORDER_BROKER=paper)에서만 합니다."); return 1

    ledger = Ledger()
    run_id = ledger.start_run(today)
    step = "1 정지 확인"
    try:
        print(f"═══ run_daily · {today} {now:%H:%M} · 창구 {label(settings.ORDER_BROKER)}{' · 연습' if practice else ''}")
        if settings.STOP_FILE.exists():
            raise RuntimeError("STOP 파일이 있습니다. 지우기 전에는 아무것도 하지 않습니다.")
        print("[1] 정지 확인   OK")

        step = "2 일봉 받기"
        if "--no-collect" in flags:
            print("[2] 일봉 받기   건너뜀 (--no-collect)")
        else:
            r = subprocess.run([sys.executable, "collect2.py"], cwd=settings.ROOT, capture_output=True, text=True)
            tail = (r.stdout.strip().splitlines() or [""])[-1]
            if r.returncode != 0:
                raise RuntimeError(f"collect2.py 실패: {tail or r.stderr.strip()[-200:]}")
            print(f"[2] 일봉 받기   OK  {tail}")

        step = "3 계획"
        names = R.load_watchlist()
        broker = get_broker(as_of=today if practice else None)
        plan = P.make_plan(today, broker, ledger)
        if plan["warnings"]:
            raise RuntimeError("장부와 잔고가 다릅니다: " + " / ".join(plan["warnings"]))
        acts = ", ".join(f"{i['name']} {i['action']}" for i in plan["items"])
        print(f"[3] 계획       OK  판단일 {plan['signal_date']} · {acts}")

        step = "4 알림"
        sent = 0
        for s in ledger.unnotified():
            what = "매수 신호" if s["action"] == "BUY" else "매도 신호"
            notify.send(f"[{what}] {s['name']}({s['symbol']})\n{s['reason']}\n판단일 {s['signal_date']}")
            ledger.mark_notified(s["key"]); sent += 1
        print(f"[4] 알림       OK  새 신호 {sent}건")

        step = "5 주문"
        prices = R.load_prices()
        seen = prices[prices["date"] < today]
        last_close = {c: float(g["close"].iloc[-1]) for c, g in seen.groupby("symbol")}
        approve = (lambda t: True) if "--yes" in flags else notify.ask
        results = O.execute(plan, broker, ledger, now, approve, last_close, send="--dry" not in flags,
                            last_bar=plan["signal_date"]) if plan["orders"] else []
        summary = ", ".join(f"{r['key'].split(':', 1)[1]} {r['status']}" for r in results) or "낼 주문 없음"
        print(f"[5] 주문       OK  {summary}")

        step = "6 맞춰 보기"
        O.reconcile(broker, ledger, quiet=True)
        ok, msg = O.book_check(broker, ledger)
        if not ok:
            raise RuntimeError(msg)
        print(f"[6] 맞춰 보기  OK  {msg}")

        step = "7 기록"
        cash, stock = snapshot(broker, ledger, names, today)
        total = cash + stock
        print(f"[7] 기록       OK  현금 {cash:,.0f} + 주식 {stock:,.0f} = {total:,.0f}원 ({total / (settings.SEED // len(names) * len(names)) - 1:+.2%})")
        bad = [r for r in results if r["status"] in ("FAILED", "UNKNOWN", "BLOCKED")]
        status = "CHECK" if bad else "OK"
        msg = f"{today} 하루 루틴 {status} · {summary} · 자산 {total:,.0f}원"
        ledger.end_run(run_id, status, msg)
        if results or bad:
            notify.send(msg)
        print("RESULT:", "ALL OK" if not bad else "확인 필요 (막히거나 미확인인 주문이 있습니다)")
        return 0 if not bad else 1
    except Exception as e:                                # 어디서 어긋났는지 남기고 멈춘다
        msg = f"{today} 하루 루틴이 [{step}] 에서 멈췄습니다: {e}"
        ledger.end_run(run_id, "FAIL", msg)
        notify.send(msg)
        if "--trace" in flags:
            traceback.print_exc()
        print(f"[{step}] FAIL  {e}\nRESULT: FAIL")
        return 1


if __name__ == "__main__":
    sys.exit(main())
