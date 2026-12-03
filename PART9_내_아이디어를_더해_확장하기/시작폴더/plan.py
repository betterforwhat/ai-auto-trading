"""
plan: "오늘 뭐 해야 해?" — 어제까지의 일봉으로 규칙을 돌려, 오늘 낼 주문을 계획서로 만든다. 주문은 하지 않는다.

① 재료     prices.sqlite (오늘 날짜 행은 장중 잠정값이므로 쓰지 않는다) · 장부(들고 있는 종목과 산 날짜) · 창구(지금 가격)
② 규칙     rule.decide() — 백테스트가 쓴 바로 그 함수
③ 출력     종목별 판단과 이유, 주문할 종목·방향·수량·예상 금액
④ 보여주기 터미널 표 · out/plan_YYYY-MM-DD.json · 새 신호는 장부 signals 에 한 번만 기록
⑤ 검산     판단일 < 주문일 · 장부 수량 = 창구 잔고 수량

실행  python plan.py            오늘 날짜로
      python plan.py 2026-09-28 그 날 아침이라고 치고
"""
from __future__ import annotations

import datetime as dt
import json
import sys

import cost
import rule as R
import settings
from broker import get_broker, label
from ledger import Ledger


def make_plan(today: str, broker, ledger: Ledger, prices=None, names: dict | None = None, save: bool = True,
              rule: dict | None = None) -> dict:
    rule = rule or R.RULE                                        # 없으면 rule.py 의 RULE (화면의 '모의로 돌려 보기' 만 다른 값을 넘긴다)
    prices = R.load_prices() if prices is None else prices
    names = names or R.load_watchlist()
    slot = settings.SEED // len(names)
    seen_all = prices[prices["date"] < today]                    # 오늘 행(잠정값)은 보지 않는다
    if seen_all.empty:
        raise SystemExit(f"{today} 이전 일봉이 없습니다.")
    signal_date = seen_all["date"].max()
    held = broker.positions()
    items, orders, warnings = [], [], []

    for code, name in names.items():
        g = seen_all[seen_all["symbol"] == code].reset_index(drop=True)
        book_qty, broker_qty = ledger.position(code), held.get(code, 0)
        if book_qty != broker_qty:
            warnings.append(f"{name}: 장부 {book_qty}주 ≠ 창구 잔고 {broker_qty}주")
        act, why = R.decide(g, ledger.entry_date(code), rule)
        item = {"symbol": code, "name": name, "action": act, "reason": why, "holding": book_qty,
                "last_close": float(g["close"].iloc[-1]), "last_bar": g["date"].iloc[-1]}
        if act in (R.BUY, R.SELL):
            item["new_signal"] = ledger.add_signal(today, code, name, act, why, signal_date)
            px = broker.price(code)
            qty = R.position_size(ledger.slot_cash(code, slot), cost.fill_price("BUY", px)) if act == R.BUY else book_qty
            if qty > 0:
                orders.append({"date": today, "symbol": code, "name": name, "side": act, "qty": int(qty),
                               "ref_price": float(px), "amount": float(qty * px), "reason": why, "signal_date": signal_date})
            else:
                item["reason"] += " (한 칸의 돈으로 1주도 살 수 없어 주문 없음)"
        items.append(item)

    plan = {"date": today, "signal_date": signal_date, "rule": rule, "broker": broker.name,
            "items": items, "orders": orders, "warnings": warnings}
    if save:
        (settings.OUT / f"plan_{today}.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    return plan


def show(plan: dict) -> None:
    r = plan["rule"]
    print(f"═══ plan · 주문일 {plan['date']} · 판단에 쓴 마지막 일봉 {plan['signal_date']} · 창구 {label(plan['broker'])}")
    print(f"    규칙: {r['name']} (돌파 {r['entry_days']}일 · 손절 -{r['stop_drop']:.0%})")
    print("\n■ 종목별 판단")
    for it in plan["items"]:
        mark = {"BUY": "산다  ", "SELL": "판다  ", "STAY": "그대로"}[it["action"]]
        print(f"  {it['name']}({it['symbol']})  보유 {it['holding']:>3}주  {mark}  {it['reason']}")
    print("\n■ 오늘 낼 주문")
    if not plan["orders"]:
        print("  없음. 신호가 없는 날이 더 많습니다.")
    for o in plan["orders"]:
        print(f"  {o['name']}({o['symbol']})  {'매수' if o['side'] == 'BUY' else '매도'} {o['qty']}주 × 약 {o['ref_price']:,.0f}원"
              f" = 약 {o['amount']:,.0f}원")
    print("\n■ 검산")
    ok1 = plan["signal_date"] < plan["date"]
    print(f"  판단일 {plan['signal_date']} < 주문일 {plan['date']}  ... {'OK' if ok1 else 'FAIL'}")
    ok2 = not plan["warnings"]
    print(f"  장부 수량 = 창구 잔고 수량  ... {'OK' if ok2 else 'FAIL  ' + ' / '.join(plan['warnings'])}")
    print(f"\n저장  out/plan_{plan['date']}.json")


if __name__ == "__main__":
    today = sys.argv[1] if len(sys.argv) > 1 else dt.date.today().isoformat()
    p = make_plan(today, get_broker(as_of=today if len(sys.argv) > 1 else None), Ledger())
    show(p)
    sys.exit(0 if p["signal_date"] < p["date"] and not p["warnings"] else 1)
