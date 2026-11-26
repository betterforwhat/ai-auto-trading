"""
backtest: "이 규칙, 지난 3년 동안 썼으면 어땠어? 그냥 들고 있는 것보다 나았어?"

① 재료     prices.sqlite (collect2.py 가 만든 일봉) · watchlist.csv
② 규칙     rule.py 의 decide()  — 오늘 종가로 판단, 다음 거래일 시가에 체결
③ 비용     settings.py 의 수수료·세금·슬리피지 (cost.py 로 계산)
④ 보여주기 규칙 vs 그냥 보유 성적표 · out/backtest_trades.csv · charts/backtest.png
⑤ 검산     장부만으로 다시 계산한 최종 자산 = 백테스트 최종 자산 · 판단일 < 체결일
           · 현금 음수 없음, 사고→팔고 순서 · 비용을 0으로 두면 결과가 같거나 더 큰가

실행
  python backtest.py                     전체 기간
  python backtest.py --from 2026-07-01   그 날짜부터만 매매 (그 전 데이터는 판단에만 사용)
  python backtest.py --grid              20일·10% 대신 다른 숫자를 넣으면? (숫자 고르기의 함정)
  python backtest.py --split 2025-06-30  앞 기간에서 1등 한 숫자가 뒤 기간에서도 1등인가?
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass

import pandas as pd

import cost
import rule as R
import settings

COLS = ["date", "symbol", "name", "side", "qty", "price", "amount", "fee", "tax", "cash_after", "signal_date", "reason"]


@dataclass
class Result:
    equity: pd.DataFrame            # date, rule, hold  (전 종목 합)
    by_symbol: pd.DataFrame         # 종목별 성적
    trades: pd.DataFrame            # 거래 장부
    seed: int
    slot: int


def stats(eq: pd.Series, dates: pd.Series, base: float | None = None) -> dict:
    """base = 출발할 때 넣은 돈. 수익률은 첫날 종가 평가액이 아니라 이 돈을 기준으로 잰다."""
    eq, dates = eq.reset_index(drop=True), dates.reset_index(drop=True)
    base = float(base) if base else float(eq.iloc[0])
    years = max((pd.to_datetime(dates.iloc[-1]) - pd.to_datetime(dates.iloc[0])).days / 365.25, 1e-9)
    dd = eq / eq.cummax().clip(lower=base) - 1
    return {"total": eq.iloc[-1] / base - 1, "cagr": (eq.iloc[-1] / base) ** (1 / years) - 1,
            "mdd": dd.min(), "mdd_date": dates.iloc[int(dd.values.argmin())]}


def run(prices: pd.DataFrame, names: dict, rule: dict | None = None, seed: int | None = None,
        start: str | None = None, end: str | None = None,
        fee: float | None = None, tax: float | None = None, slip: float | None = None) -> Result:
    rule = rule or R.RULE
    seed = seed or settings.SEED
    slot = seed // len(names)                          # 종목마다 같은 크기의 칸막이 통장
    n = rule["entry_days"]
    trades, rows, eq_rule, eq_hold = [], [], None, None

    for code, name in names.items():
        g = prices[prices["symbol"] == code].reset_index(drop=True)
        if end:
            g = g[g["date"] <= end].reset_index(drop=True)
        first = n + 1                                  # 규칙이 처음 판단할 수 있게 된 다음 날 = 출발선
        if start:
            first = max(first, int((g["date"] < start).sum()))
        if first >= len(g):
            raise SystemExit(f"{name}: 데이터가 모자랍니다 ({len(g)}일)")

        cash, qty, entry, buy_out, wins, rounds, days_in = float(slot), 0, None, 0.0, 0, 0, 0
        h_px = cost.fill_price("BUY", g["open"].iloc[first], slip)      # 그냥 보유: 출발일 시가에 사서 끝까지
        h_qty = cost.max_qty(slot, h_px, fee)
        h_cash = slot - cost.buy(h_qty, h_px, fee)[0]
        e_rule, e_hold = [], []

        for i in range(first, len(g)):
            d, o, c = g["date"].iloc[i], g["open"].iloc[i], g["close"].iloc[i]
            seen = g.iloc[:i]                                           # 어제까지의 일봉만 본다
            act, why = R.decide(seen, entry, rule)
            if act == R.BUY and qty == 0:
                px = cost.fill_price("BUY", o, slip)
                q = cost.max_qty(min(cash, settings.MAX_ORDER_KRW), px, fee)      # rule.position_size 와 같은 계산
                if q > 0:
                    out, f = cost.buy(q, px, fee)
                    cash -= out; qty, entry, buy_out = q, d, out
                    trades.append(dict(zip(COLS, [d, code, name, "BUY", q, px, q * px, f, 0.0, cash, seen["date"].iloc[-1], why])))
            elif act == R.SELL and qty > 0:
                px = cost.fill_price("SELL", o, slip)
                inn, f, t = cost.sell(qty, px, fee, tax)
                cash += inn; rounds += 1; wins += int(inn > buy_out)
                trades.append(dict(zip(COLS, [d, code, name, "SELL", qty, px, qty * px, f, t, cash, seen["date"].iloc[-1], why])))
                qty, entry = 0, None
            days_in += int(qty > 0)
            e_rule.append(cash + qty * c)
            e_hold.append(h_cash + h_qty * c)

        dates = g["date"].iloc[first:].reset_index(drop=True)
        er, eh = pd.Series(e_rule, index=dates), pd.Series(e_hold, index=dates)
        eq_rule = er if eq_rule is None else eq_rule.add(er, fill_value=slot)
        eq_hold = eh if eq_hold is None else eq_hold.add(eh, fill_value=slot)
        sr, sh = stats(er, dates, slot), stats(eh, dates, slot)
        rows.append({"symbol": code, "name": name, "rule_total": er.iloc[-1] / slot - 1, "hold_total": eh.iloc[-1] / slot - 1,
                     "rule_mdd": sr["mdd"], "hold_mdd": sh["mdd"], "trades": sum(t["symbol"] == code for t in trades),
                     "rounds": rounds, "wins": wins, "days_in": days_in / len(dates), "holding": qty})

    eq = pd.DataFrame({"date": eq_rule.index, "rule": eq_rule.values, "hold": eq_hold.values})
    tr = pd.DataFrame(trades, columns=COLS).sort_values(["date", "symbol"]).reset_index(drop=True)
    return Result(eq, pd.DataFrame(rows), tr, seed, slot)


# ── ⑤ 검산 ─────────────────────────────────────────────────
def verify(res: Result, prices: pd.DataFrame, names: dict, rule: dict, start: str | None) -> list[tuple[str, bool, str]]:
    checks, tr = [], res.trades
    total = 0.0                                         # 1. 장부만 가지고 처음부터 다시 계산
    for code in names:
        cash, qty = float(res.slot), 0
        for t in tr[tr["symbol"] == code].itertuples():
            if t.side == "BUY":
                cash -= t.amount + t.fee; qty += t.qty
            else:
                cash += t.amount - t.fee - t.tax; qty -= t.qty
        total += cash + qty * prices[prices["symbol"] == code]["close"].iloc[-1]
    final = res.equity["rule"].iloc[-1]
    checks.append(("장부로 다시 계산한 최종 자산 = 백테스트 최종 자산", abs(total - final) < 1, f"{total:,.0f} vs {final:,.0f}"))

    ok = bool((tr["signal_date"] < tr["date"]).all()) if len(tr) else True      # 2. 내일 신문을 미리 보지 않았는가
    checks.append(("모든 거래에서 판단일 < 체결일", ok, f"{len(tr)}건"))

    cash_ok = bool((tr["cash_after"] >= -1e-6).all()) if len(tr) else True      # 3. 없는 돈·없는 주식을 쓰지 않았는가
    seq_ok = True
    for code in names:
        sides = list(tr[tr["symbol"] == code]["side"])
        seq_ok &= all(s == ("BUY" if k % 2 == 0 else "SELL") for k, s in enumerate(sides))
    checks.append(("현금 음수 없음 · 사고→팔고 순서 지킴", cash_ok and seq_ok, ""))

    free = run(prices, names, rule, res.seed, start, fee=0.0, tax=0.0, slip=0.0)  # 4. 비용을 없애면 같거나 커지는가
    f_final, paid = free.equity["rule"].iloc[-1], float((tr["fee"] + tr["tax"]).sum())
    checks.append(("비용 0으로 돌린 결과 ≥ 비용 넣은 결과", f_final >= final - 1,
                   f"{f_final:,.0f} ≥ {final:,.0f} (낸 수수료·세금 {paid:,.0f}원)"))
    return checks


# ── ④ 보여주기 ───────────────────────────────────────────────
def korean_font() -> None:
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    have = {f.name for f in font_manager.fontManager.ttflist}
    for name in ("Apple SD Gothic Neo", "Malgun Gothic", "NanumGothic", "Noto Sans CJK KR"):
        if name in have:
            plt.rcParams["font.family"] = name
            break
    plt.rcParams["axes.unicode_minus"] = False


def chart(res: Result, rule: dict, path) -> None:
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from matplotlib.ticker import FuncFormatter
    korean_font()
    BG, PANEL, GRID, INK, MUTED = "#0b1224", "#0f172a", "#1f2a44", "#e5e7eb", "#94a3b8"
    C_RULE, C_HOLD = "#a9b4ff", "#e0b23c"
    eq, x = res.equity, pd.to_datetime(res.equity["date"])
    fig, (ax, axd) = plt.subplots(2, 1, figsize=(14, 7.6), dpi=100, sharex=True,
                                  gridspec_kw={"height_ratios": [3, 1.2], "hspace": 0.08})
    fig.patch.set_facecolor(BG)
    for a in (ax, axd):
        a.set_facecolor(PANEL); a.grid(True, color=GRID, linewidth=0.6, alpha=0.6); a.set_axisbelow(True)
        a.tick_params(colors=MUTED, labelsize=9)
        for s in a.spines.values(): s.set_color(GRID)
    ax.plot(x, eq["hold"] / 1e4, color=C_HOLD, linewidth=1.6, label="그냥 들고 있기")
    ax.plot(x, eq["rule"] / 1e4, color=C_RULE, linewidth=2.0, label=f"규칙: {rule['name']}")
    ax.axhline(res.seed / 1e4, color=MUTED, linewidth=0.8, linestyle="--")
    ax.set_ylabel("자산(만원)", color=MUTED); ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.legend(facecolor=PANEL, edgecolor=GRID, labelcolor=INK, loc="upper left", fontsize=10)
    ax.set_title(f"같은 {res.seed / 1e4:,.0f}만원으로 출발 · {eq['date'].iloc[0]} ~ {eq['date'].iloc[-1]} · 수수료·세금 포함",
                 color=INK, fontsize=12, pad=10)
    for col, c in (("hold", C_HOLD), ("rule", C_RULE)):
        dd = (eq[col] / eq[col].cummax() - 1) * 100
        axd.plot(x, dd, color=c, linewidth=1.2); axd.fill_between(x, dd, 0, color=c, alpha=0.12)
    axd.set_ylabel("고점 대비 하락(%)", color=MUTED)
    axd.xaxis.set_major_locator(mdates.MonthLocator(interval=3)); axd.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    fig.savefig(path, facecolor=BG, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)


def _pad(s: str, width: int) -> str:
    return s + " " * max(0, width - sum(2 if ord(ch) > 0x2E80 else 1 for ch in s))     # 한글은 두 칸


def report(res: Result) -> None:
    eq = res.equity
    sr, sh = stats(eq["rule"], eq["date"], res.seed), stats(eq["hold"], eq["date"], res.seed)
    print(f"\n■ 종목별  (한 칸 {res.slot:,}원씩)")
    print(f"  {_pad('종목', 12)}{'규칙':>7}{'그냥 보유':>8}  {'규칙 낙폭':>7}{'보유 낙폭':>7}  {'거래':>3}  {'이긴 판':>5}  {'주식 든 날':>6}")
    for r in res.by_symbol.itertuples():
        print(f"  {_pad(r.name, 12)}{r.rule_total:>+9.1%}{r.hold_total:>+12.1%}  {r.rule_mdd:>10.1%}{r.hold_mdd:>10.1%}"
              f"  {r.trades:>5}  {f'{r.wins}/{r.rounds}':>7}  {r.days_in:>9.0%}")
    print(f"\n■ 합계  {eq['date'].iloc[0]} ~ {eq['date'].iloc[-1]}  ({len(eq)}거래일)")
    print(f"  {_pad('', 10)}{'최종 자산':>13}{'총수익률':>8}{'연환산':>7}{'최대낙폭':>7}   가장 아팠던 날")
    for label, col, s in (("규칙", "rule", sr), ("그냥 보유", "hold", sh)):
        print(f"  {_pad(label, 10)}{eq[col].iloc[-1]:>15,.0f}원{s['total']:>+11.1%}{s['cagr']:>+9.1%}{s['mdd']:>10.1%}   {s['mdd_date']}")
    diff = eq["rule"].iloc[-1] - eq["hold"].iloc[-1]
    print(f"  → 규칙이 그냥 보유보다 {abs(diff):,.0f}원 {'더 벌었다' if diff > 0 else '덜 벌었다'}"
          f" · 최대낙폭은 규칙이 {'더 얕다' if sr['mdd'] > sh['mdd'] else '더 깊다'}")


# ── 숫자 고르기의 함정 ─────────────────────────────────────────
GRID_DAYS, GRID_DROP = [5, 10, 20, 40, 60], [0.05, 0.10, 0.15, 0.20]


def grid(prices, names, start=None, end=None) -> pd.DataFrame:
    rows = []
    for d in GRID_DAYS:
        for s in GRID_DROP:
            res = run(prices, names, {"name": "고가 돌파", "entry_days": d, "stop_drop": s}, start=start, end=end)
            st = stats(res.equity["rule"], res.equity["date"], res.seed)
            rows.append({"entry_days": d, "stop_drop": s, "total": st["total"], "mdd": st["mdd"], "trades": len(res.trades)})
    return pd.DataFrame(rows)


def print_grid(df: pd.DataFrame, title: str) -> None:
    print(f"\n■ {title}")
    pv = df.pivot(index="entry_days", columns="stop_drop", values="total")
    print(f"  {_pad('돌파 기준일＼손절 폭', 22)}" + "".join(f"{f'-{c:.0%}':>9}" for c in pv.columns))
    for d, row in pv.iterrows():
        print(f"  {_pad(f'{d}일', 22)}" + "".join(f"{v:>+9.0%}" for v in row))
    best, worst = df.loc[df["total"].idxmax()], df.loc[df["total"].idxmin()]
    print(f"  1등 {int(best.entry_days)}일/-{best.stop_drop:.0%} {best.total:+.0%}  ·  꼴찌 {int(worst.entry_days)}일/-{worst.stop_drop:.0%} {worst.total:+.0%}"
          f"  ·  같은 규칙인데 숫자만 바꿔 {(best.total - worst.total) * 100:,.0f}%p 차이")


def main():
    ap = argparse.ArgumentParser(description="규칙을 과거에 대 보기")
    ap.add_argument("--from", dest="start", help="이 날짜부터 매매 (YYYY-MM-DD)")
    ap.add_argument("--grid", action="store_true", help="다른 숫자를 넣으면?")
    ap.add_argument("--split", help="이 날짜 앞에서 고른 숫자를 뒤에서 확인 (YYYY-MM-DD)")
    a = ap.parse_args()

    prices, names, rule = R.load_prices(), R.load_watchlist(), R.RULE
    print(f"═══ backtest · {rule['name']} (돌파 {rule['entry_days']}일 · 손절 -{rule['stop_drop']:.0%}) · 종목 {len(names)}개"
          f" · 데이터 ~{prices['date'].max()} · 시작 자금 {settings.SEED:,}원")
    print(f"    비용: 수수료 {settings.FEE_RATE:.3%} · 매도세 {settings.SELL_TAX_RATE:.2%} · 슬리피지 {settings.SLIPPAGE:.2%}")

    if a.split:
        g1, g2 = grid(prices, names, end=a.split), grid(prices, names, start=a.split)
        print_grid(g1, f"앞 기간 (~{a.split}) 성적")
        print_grid(g2, f"뒤 기간 ({a.split}~) 성적")
        b = g1.loc[g1["total"].idxmax()]
        after = g2[(g2["entry_days"] == b.entry_days) & (g2["stop_drop"] == b.stop_drop)].iloc[0]
        rank = int((g2["total"] > after.total).sum()) + 1
        ref = run(prices, names, rule, start=a.split)
        hold = ref.equity["hold"].iloc[-1] / ref.seed - 1
        print(f"\n■ 앞 기간 1등 {int(b.entry_days)}일/-{b.stop_drop:.0%} ({b.total:+.0%}) 는 뒤 기간에서 {after.total:+.0%} — {len(g2)}개 중 {rank}등"
              f"  (같은 뒤 기간 그냥 보유 {hold:+.0%})")
        return

    if a.grid:
        g = grid(prices, names, start=a.start)
        print_grid(g, "숫자만 바꿔 본 총수익률 (같은 비용 · 끝은 같은 날 · 출발일은 돌파 기준일만큼 뒤)")
        g.to_csv(settings.OUT / "backtest_grid.csv", index=False)
        print("\n저장  out/backtest_grid.csv")
        return

    res = run(prices, names, rule, start=a.start)
    report(res)
    print("\n■ 검산")
    checks = verify(res, prices, names, rule, a.start)
    for name, ok, detail in checks:
        print(f"  {_pad(name, 52)} ... {'OK' if ok else 'FAIL'}  {detail}")

    res.trades.round(2).to_csv(settings.OUT / "backtest_trades.csv", index=False)
    res.equity.round(0).to_csv(settings.OUT / "backtest_equity.csv", index=False)
    chart(res, rule, settings.CHARTS / "backtest.png")
    print(f"\n저장  out/backtest_trades.csv ({len(res.trades)}건) · out/backtest_equity.csv · charts/backtest.png")
    ok_all = all(ok for _, ok, _ in checks)
    print("RESULT:", "ALL OK" if ok_all else "FAIL")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    main()
