"""
rehearsal: "지난 몇 달을 하루씩 다시 살아 보면, 이 시스템은 뭘 했을까?"

백테스트는 계산기로 한 번에 훑는다. 리허설은 실제로 쓸 부품(plan → guard → order → 장부 → 가상 증권사)을
그 날 아침 09:05 라고 치고 하루씩 돌린다. 둘의 거래와 최종 자산이 같으면, 과거 시험과 실제 운영이 같은 규칙으로 움직인다는 뜻이다.

① 재료     prices.sqlite · 임시 장부와 임시 가상 계좌 (out/rehearsal/ — 진짜 장부는 건드리지 않는다)
② 진행     날마다: 어제까지의 일봉으로 계획 → 검문소 → (승인은 자동) → 그 날 시가에 체결 → 장부 기록
③ 보여주기 날짜별 주문 기록 · 검문소가 막은 주문 · 최종 자산
④ 검산     리허설의 거래 = 백테스트의 거래 (날짜·종목·방향·수량) · 최종 자산 차이 1원 미만 · 장부 = 잔고

실행  python rehearsal.py                    최근 120거래일
      python rehearsal.py --from 2026-03-02  그 날부터
"""
from __future__ import annotations

import argparse
import datetime as dt
import shutil
import sys

import backtest
import order as O
import plan as P
import rule as R
import settings
from broker import PaperBroker
from ledger import Ledger


def run(start: str, prices=None, names=None, quiet: bool = False):
    prices = R.load_prices() if prices is None else prices
    names = names or R.load_watchlist()
    work = settings.OUT / "rehearsal"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)

    one = prices[prices["symbol"] == next(iter(names))].reset_index(drop=True)
    first = max(R.RULE["entry_days"] + 1, int((one["date"] < start).sum()))
    days = one["date"].iloc[first:].tolist()
    opens = {(r.symbol, r.date): float(r.open) for r in prices.itertuples()}
    closes = {(r.symbol, r.date): float(r.close) for r in prices.itertuples()}

    clock = {"d": days[0]}
    slot = settings.SEED // len(names)                     # 백테스트와 같은 돈으로 출발 (한 칸 × 종목 수)
    broker = PaperBroker(work / "paper_account.json", price_fn=lambda c: opens[(c, clock["d"])], seed=slot * len(names))
    ledger = Ledger(work / "ledger.sqlite")
    blocked, equity = [], []
    if not quiet:
        print(f"\n■ 하루씩 진행  {days[0]} ~ {days[-1]}  ({len(days)}거래일)")
    for d in days:
        clock["d"] = d
        now = dt.datetime.combine(dt.date.fromisoformat(d), dt.time(9, 5))
        plan = P.make_plan(d, broker, ledger, prices, names, save=False)
        if plan["orders"]:
            seen = prices[prices["date"] < d]
            last_close = {c: float(g["close"].iloc[-1]) for c, g in seen.groupby("symbol")}
            res = O.execute(plan, broker, ledger, now, approve=lambda t: True, last_close=last_close,
                            quiet=True, verify_file=False, last_bar=plan["signal_date"], poll=1)
            for o, r in zip(plan["orders"], res):
                if r["status"] == "BLOCKED":
                    blocked.append((d, o["name"], o["side"], r["why"]))
                if not quiet:
                    side = "매수" if o["side"] == "BUY" else "매도"
                    tail = f"@ {r['fill_price']:,.0f}" if r["status"] == "FILLED" else f"({r.get('why', '')})"
                    print(f"  {d}  {backtest._pad(o['name'], 12)} {side} {o['qty']:>4}주  {r['status']:<8} {tail}")
        stock = sum(q * closes[(c, d)] for c, q in broker.positions().items())
        equity.append((d, broker.cash() + stock))
        ledger.save_equity(d, broker.cash(), stock)
    return days, broker, ledger, blocked, equity


def main():
    ap = argparse.ArgumentParser(description="지난 날들을 하루씩 다시 살아 보기")
    ap.add_argument("--from", dest="start", help="시작 날짜 (YYYY-MM-DD). 기본: 최근 120거래일")
    a = ap.parse_args()
    prices, names = R.load_prices(), R.load_watchlist()
    all_days = sorted(prices["date"].unique())
    start = a.start or all_days[-120]
    print(f"═══ rehearsal · {R.RULE['name']} · {start} 부터 · 시작 자금 {settings.SEED:,}원 · 가상 증권사")

    days, broker, ledger, blocked, equity = run(start, prices, names)
    final = equity[-1][1]
    print(f"\n■ 결과  주문 {len(ledger.orders())}건 (체결 {len(ledger.fills())}건 · 검문소가 막음 {len(blocked)}건)"
          f" · 최종 자산 {final:,.0f}원 ({final / settings.SEED - 1:+.1%})")
    for d, name, side, why in blocked:
        print(f"  막힌 주문  {d} {name} {side}  {why}")

    bt = backtest.run(prices, names, R.RULE, start=start)
    mine = [(r["date"], r["symbol"], r["side"], r["fill_qty"]) for r in ledger.fills()]
    theirs = [(t.date, t.symbol, t.side, t.qty) for t in bt.trades.itertuples()]
    bt_final = bt.equity["rule"].iloc[-1]
    held = broker.positions()
    book_ok = all(ledger.position(c) == held.get(c, 0) for c in names)
    checks = [
        ("리허설의 거래 = 백테스트의 거래", sorted(mine) == sorted(theirs), f"{len(mine)}건 vs {len(theirs)}건"),
        ("최종 자산 차이 1원 미만", abs(final - bt_final) < 1, f"{final:,.0f} vs {bt_final:,.0f}"),
        ("장부 수량 = 가상 증권사 잔고", book_ok, ""),
    ]
    print("\n■ 검산")
    for name, ok, detail in checks:
        print(f"  {backtest._pad(name, 34)} ... {'OK' if ok else 'FAIL'}  {detail}")
    print("\n저장  out/rehearsal/ledger.sqlite · out/rehearsal/paper_account.json")
    ok_all = all(ok for _, ok, _ in checks)
    print("RESULT:", "ALL OK" if ok_all else "FAIL")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
