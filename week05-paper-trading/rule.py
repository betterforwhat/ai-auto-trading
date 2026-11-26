"""
rule: "언제 사고, 얼마나 사고, 언제 팔 건데?" — 규칙은 이 파일 하나에만 적는다.

규칙틀 (규칙틀.md 의 다섯 칸)
  ① 대상    watchlist.csv 의 종목
  ② 사는 조건  오늘 종가 > 오늘을 뺀 직전 20거래일의 고가 중 최댓값        → signal(df)
  ③ 크기    종목마다 같은 금액 한 칸. 그 돈으로 살 수 있는 만큼만          → position_size(cash, price)
  ④ 파는 조건  산 뒤 가장 높았던 종가에서 10% 이상 내려오면 전부 판다       → should_stop(drop)
  ⑤ 검산    판단에 쓴 마지막 날짜 < 주문하는 날짜 (오늘 종가로 판단하고, 다음 거래일 아침에 움직인다)

백테스트(backtest.py)도, 오늘의 계획(plan.py)도 아래 decide() 하나만 부른다.
여기 숫자를 바꾸면 과거 시험과 실제 주문이 함께 바뀐다.
"""
from __future__ import annotations

import sqlite3

import pandas as pd

import cost
import settings

RULE = {
    "name": "20일 고가 돌파",
    "entry_days": 20,     # 직전 며칠의 고가를 넘어야 사는가
    "stop_drop": 0.10,    # 산 뒤 최고 종가에서 몇 % 내려오면 파는가 (0.10 = 10%)
}

BUY, SELL, STAY = "BUY", "SELL", "STAY"


def signal(df: pd.DataFrame, rule: dict = RULE) -> bool | None:
    """
    사는 조건. df = 판단하는 날까지의 일봉(오래된 날 → 최근 날, 열: high, close)
    True 신호 / False 신호 없음 / None 데이터가 모자라 판단 불가
    """
    n = rule["entry_days"]
    if len(df) < n + 1:
        return None
    today = df["close"].iloc[-1]
    high_n = df["high"].iloc[-(n + 1):-1].max()         # 오늘을 뺀 직전 n거래일
    return bool(today > high_n)


def position_size(cash: float, price: float) -> int:
    """크기. 한 칸의 돈(cash)으로 수수료까지 내고 살 수 있는 최대 수량. 단, 한 건 한도(MAX_ORDER_KRW)를 넘지 않는다."""
    return cost.max_qty(min(cash, settings.MAX_ORDER_KRW), price)


def should_stop(drop: float, rule: dict = RULE) -> bool:
    """파는 조건. drop = 산 뒤 최고 종가 대비 지금 종가의 등락률 (예: -0.12 = 12% 내려옴)"""
    return drop <= -rule["stop_drop"]


def decide(df: pd.DataFrame, entry_date: str | None, rule: dict = RULE) -> tuple[str, str]:
    """
    오늘 종가까지 보고 다음 거래일에 할 일을 정한다.
    entry_date: 지금 들고 있으면 산 날짜(YYYY-MM-DD), 안 들고 있으면 None
    반환: (BUY | SELL | STAY, 사람이 읽는 이유 한 줄)
    """
    n, today = rule["entry_days"], df["close"].iloc[-1]
    if entry_date is None:
        s = signal(df, rule)
        if s is None:
            return STAY, f"데이터 {len(df)}일 (필요 {n + 1}일) → 판단 보류"
        high_n = df["high"].iloc[-(n + 1):-1].max()
        if s:
            return BUY, f"종가 {today:,.0f} > 직전 {n}일 최고가 {high_n:,.0f} → 산다"
        return STAY, f"종가 {today:,.0f} ≤ 직전 {n}일 최고가 {high_n:,.0f} → 기다린다"
    held = df[df["date"] >= entry_date]
    if held.empty:                                       # 오늘 샀고 아직 종가가 없다
        return STAY, f"{entry_date} 매수 직후 → 지켜본다"
    peak = held["close"].max()
    drop = today / peak - 1
    if should_stop(drop, rule):
        return SELL, f"종가 {today:,.0f} = 산 뒤 최고 {peak:,.0f} 대비 {drop:+.1%} (한도 -{rule['stop_drop']:.0%}) → 판다"
    return STAY, f"종가 {today:,.0f} = 산 뒤 최고 {peak:,.0f} 대비 {drop:+.1%} (한도 -{rule['stop_drop']:.0%}) → 들고 간다"


# ── 일봉 창고 읽기 (collect2.py 가 만든 prices.sqlite) ─────────────
def load_prices(until: str | None = None) -> pd.DataFrame:
    """symbol, date, open, high, low, close, volume. until(YYYY-MM-DD) 을 주면 그 날짜까지만."""
    if not settings.PRICES_DB.exists():
        raise SystemExit("prices.sqlite 가 없습니다. 먼저 python collect2.py 를 실행하세요.")
    con = sqlite3.connect(settings.PRICES_DB)
    q = "SELECT symbol, date, open, high, low, close, volume FROM prices"
    df = pd.read_sql(q + (" WHERE date <= ?" if until else "") + " ORDER BY symbol, date",
                     con, params=[until] if until else None)
    con.close()
    return df


def load_watchlist() -> dict[str, str]:
    w = pd.read_csv(settings.WATCHLIST, dtype=str)
    return dict(zip(w["code"].str.strip(), w["name"].str.strip()))


if __name__ == "__main__":
    prices, names = load_prices(), load_watchlist()
    n = RULE["entry_days"]
    print(f"═══ 규칙: {RULE['name']} · 사는 조건 직전 {n}일 고가 돌파 · 파는 조건 최고 종가 대비 -{RULE['stop_drop']:.0%}")
    print("\n■ 오늘 기준 (아무것도 안 들고 있다고 할 때)")
    for code, name in names.items():
        g = prices[prices["symbol"] == code].reset_index(drop=True)
        act, why = decide(g, None)
        print(f"  {name}({code}) {g['date'].iloc[-1]}  {why}")
    print("\n■ 신호는 얼마나 자주 났나")
    for code, name in names.items():
        g = prices[prices["symbol"] == code].reset_index(drop=True)
        hit = g["close"] > g["high"].rolling(n).max().shift(1)
        days = g.loc[hit, "date"].tolist()
        print(f"  {name}({code}) {len(g)}거래일 중 {len(days)}일 ({len(days) / len(g):.1%}) · 최근 {', '.join(days[-3:]) or '없음'}")
