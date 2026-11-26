# 규칙틀.md 의 첫 규칙 다섯 칸을 rule.py 로 만들게 한다
언제 쓰나: 3주차 README 걸음 1 (규칙틀 읽기) 끝의 첫 번째 "Claude에게" (`my-work/` 에서 따라 하는 경우, `rule.py` 가 아직 없을 때)

## 치는 말
```text
규칙틀.md 의 "이 강의의 첫 규칙" 다섯 칸을 rule.py 로 만들어 줘. 숫자는 RULE 한 곳에만 두고 함수 이름은 signal, position_size, should_stop 으로. 만든 뒤 python rule.py 를 실행해서 결과 창을 그대로 보여 줘.
```

## 실제 결과 (2026-11-26, Claude Code 하위 에이전트, 모델 sonnet)

> 이 결과는 Claude Code(하위 에이전트, 모델 sonnet)가 위 프롬프트를 받아 실제로 실행한 기록이에요. 폴더는 3주차 시작 상태(`settings.py` `cost.py` `규칙틀.md` 와 2주차의 일봉 `prices.csv` `prices.sqlite` `manifest.json` `watchlist.csv`)이고 `rule.py` 는 없었어요. 아래 `rule.py` 는 이 실행에서 Claude 가 새로 쓴 것이고, 완성본 `week03-rule/rule.py` 를 베낀 것이 아니에요.

### Claude의 답
`규칙틀.md` 를 읽고 다섯 칸을 `rule.py` 에 옮겼어요. 칸마다 이렇게 구현했어요.

- ① 대상: `watchlist.csv` 의 세 종목. `load_watchlist()` 가 읽어요(보여 주기용).
- ② 사는 조건: `signal(df)`. 오늘 종가가 오늘을 뺀 직전 20거래일 고가의 최댓값보다 크면 `True`예요. 데이터가 21일보다 적으면 `False` 가 아니라 `None`(판단 불가)을 돌려줘요.
- ③ 크기: `position_size(cash, price)`. 한 칸의 돈과 한 건 한도(`settings.MAX_ORDER_KRW`) 중 작은 쪽으로, 수수료까지 내고 살 수 있는 최대 수량을 `cost.max_qty` 로 구해요.
- ④ 파는 조건: `should_stop(drop)`. 산 뒤 최고 종가 대비 등락률이 -10% 이하이면 `True` 예요.
- ⑤ 검산: 이 파일은 "판단"만 해요. 다음 거래일 시가 체결과 장부 검산은 4주차의 `backtest.py` 가 맡아서, 여기에는 넣지 않았어요.

숫자는 `RULE` 딕셔너리(`entry_days` 20, `stop_drop` 0.10)에만 있고 함수 안에는 없어요. 굴릴 돈 1,000만 원과 한 건 한도는 이미 `settings.py` 에 있는 값을 읽어서 써요. 실행 결과예요.

```text
═══ 규칙: 20일 고가 돌파 · 사는 조건 직전 20일 고가 돌파 · 파는 조건 최고 종가 대비 -10%
    한 칸 3,333,333원 (굴릴 돈 10,000,000원 ÷ 3종목)

■ 오늘 기준 (아무것도 안 들고 있다고 할 때)
  삼성전자(005930) 2026-10-16  종가 217,000 ≤ 직전 20일 최고가 286,500 → 기다린다
  SK하이닉스(000660) 2026-10-16  종가 1,265,000 ≤ 직전 20일 최고가 1,935,000 → 기다린다
  현대차(005380) 2026-10-16  종가 314,000 ≤ 직전 20일 최고가 375,000 → 기다린다

■ 신호는 얼마나 자주 났나
  삼성전자(005930) 728거래일 중 84일 (11.5%) · 최근 2026-06-01, 2026-06-02, 2026-09-23
  SK하이닉스(000660) 728거래일 중 83일 (11.4%) · 최근 2026-06-19, 2026-06-22, 2026-09-08
  현대차(005380) 728거래일 중 41일 (5.6%) · 최근 2026-05-13, 2026-05-14, 2026-08-14
```

읽는 법: 오늘(2026-10-16) 세 종목 모두 "기다린다"예요. 신호는 삼성전자 728거래일 중 84일(11.5%)뿐이라 신호 없는 날이 훨씬 많아요. 함수 세 개도 직접 불러 봤는데 `position_size(3333333, 284685)` 는 11, `should_stop(-0.12)` 는 True, `should_stop(-0.05)` 는 False 예요. 정확히 -10% 인 `should_stop(-0.10)` 도 True 예요(이상이니까).

### 돌린 명령과 출력
```bash
cd ~/my-work
python rule.py
```
(출력은 위 "Claude의 답"의 결과 창과 같아요. 종료 코드 0.)
```bash
python -c "
import rule as R
print(R.position_size(3333333, 284685))
print(R.should_stop(-0.12))
print(R.should_stop(-0.05))
print(R.should_stop(-0.10))"
```
```text
11
True
False
True
```

### 바뀐 파일
`diff -rq before/ ~/my-work` (`__pycache__` 제외):
```text
Only in ~/my-work: charts
Only in ~/my-work: out
Only in ~/my-work: rule.py
```
`charts/` 와 `out/` 는 `rule.py` 가 `settings.py` 를 불러올 때 `settings.py` 가 만드는 빈 폴더예요. 새로 만든 `rule.py` 전문은 아래예요.

```python
"""
rule: 규칙틀.md "이 강의의 첫 규칙 — 20일 고가 돌파" 다섯 칸을 코드로 옮긴 파일.

  ① 대상      watchlist.csv 의 세 종목
  ② 사는 조건  오늘 종가 > 오늘을 뺀 직전 20거래일 고가의 최댓값   → signal(df)
  ③ 크기      한 칸(굴릴 돈 ÷ 종목 수)으로 살 수 있는 최대 수량. 한 건은 한도를 넘지 않는다 → position_size(cash, price)
  ④ 파는 조건  산 뒤 가장 높았던 종가에서 10% 이상 내려오면 전부 판다 → should_stop(drop)
  ⑤ 검산      오늘 종가로 판단하고 다음 거래일 시가에 체결 (이 파일은 판단만 한다. 체결·검산은 backtest.py)

숫자는 아래 RULE 한 곳에만 둔다. 함수 안에는 숫자를 적지 않는다.
실행: python rule.py     오늘 기준 판단과, 과거에 신호가 얼마나 자주 났는지 보여 준다. 주문은 하지 않는다.
"""
from __future__ import annotations

import sqlite3

import pandas as pd

import cost
import settings

RULE = {
    "name": "20일 고가 돌파",
    "entry_days": 20,     # ② 직전 며칠의 고가를 넘어야 사는가 (오늘은 뺀다)
    "stop_drop": 0.10,    # ④ 산 뒤 최고 종가에서 몇 % 내려오면 파는가 (0.10 = 10%)
}


def signal(df: pd.DataFrame, rule: dict = RULE) -> bool | None:
    """② 사는 조건. df = 판단하는 날까지의 일봉(오래된 날 → 최근 날, 열: high, close).
    True 신호 / False 신호 없음 / None 데이터가 모자라 판단 불가."""
    n = rule["entry_days"]
    if len(df) < n + 1:
        return None
    today_close = df["close"].iloc[-1]
    high_n = df["high"].iloc[-(n + 1):-1].max()          # 오늘을 뺀 직전 n거래일의 고가 최댓값
    return bool(today_close > high_n)


def position_size(cash: float, price: float) -> int:
    """③ 크기. cash(한 칸의 돈)으로 수수료까지 내고 살 수 있는 최대 수량. 한 건 한도(settings.MAX_ORDER_KRW)를 넘지 않는다."""
    return cost.max_qty(min(cash, settings.MAX_ORDER_KRW), price)


def should_stop(drop: float, rule: dict = RULE) -> bool:
    """④ 파는 조건. drop = 산 뒤 최고 종가 대비 지금 종가의 등락률 (예: -0.12 = 12% 내려옴)."""
    return drop <= -rule["stop_drop"]


# ── 보여 주기용 (판단 규칙이 아니다) ───────────────────────
def load_prices() -> pd.DataFrame:
    con = sqlite3.connect(settings.PRICES_DB)
    df = pd.read_sql("SELECT symbol, date, open, high, low, close, volume FROM prices ORDER BY symbol, date", con)
    con.close()
    return df


def load_watchlist() -> dict[str, str]:
    w = pd.read_csv(settings.WATCHLIST, dtype=str)
    return dict(zip(w["code"].str.strip(), w["name"].str.strip()))


if __name__ == "__main__":
    prices, names = load_prices(), load_watchlist()
    n = RULE["entry_days"]
    cash_per_slot = settings.SEED / len(names)
    print(f"═══ 규칙: {RULE['name']} · 사는 조건 직전 {n}일 고가 돌파 · 파는 조건 최고 종가 대비 -{RULE['stop_drop']:.0%}")
    print(f"    한 칸 {cash_per_slot:,.0f}원 (굴릴 돈 {settings.SEED:,}원 ÷ {len(names)}종목)")
    print("\n■ 오늘 기준 (아무것도 안 들고 있다고 할 때)")
    for code, name in names.items():
        g = prices[prices["symbol"] == code].reset_index(drop=True)
        s = signal(g)
        close = g["close"].iloc[-1]
        high_n = g["high"].iloc[-(n + 1):-1].max()
        if s is None:
            why = f"데이터 {len(g)}일 (필요 {n + 1}일) → 판단 보류"
        elif s:
            why = f"종가 {close:,.0f} > 직전 {n}일 최고가 {high_n:,.0f} → 산다 (다음 거래일 시가, {position_size(cash_per_slot, close)}주 안팎)"
        else:
            why = f"종가 {close:,.0f} ≤ 직전 {n}일 최고가 {high_n:,.0f} → 기다린다"
        print(f"  {name}({code}) {g['date'].iloc[-1]}  {why}")
    print("\n■ 신호는 얼마나 자주 났나")
    for code, name in names.items():
        g = prices[prices["symbol"] == code].reset_index(drop=True)
        days = [g["date"].iloc[i] for i in range(n, len(g)) if signal(g.iloc[: i + 1])]
        print(f"  {name}({code}) {len(g)}거래일 중 {len(days)}일 ({len(days) / len(g):.1%}) · 최근 {', '.join(days[-3:]) or '없음'}")
```

## 나와야 하는 것과 다르면
- 숫자는 같아야 한다: 오늘 기준 세 종목 모두 "기다린다"(217,000 / 286,500, 1,265,000 / 1,935,000, 314,000 / 375,000), 신호 일수 84 · 83 · 41일(11.5% · 11.4% · 5.6%), `position_size(3333333, 284685)` = 11.
- 함수 이름은 `signal` `position_size` `should_stop` 이어야 하고, 숫자 20 과 0.10 은 코드(함수 안)에는 없고 `RULE` 에만 있어야 한다(설명 글이나 주석에 20 이 적혀 있는 것은 괜찮다).
- 출력 문구(예: 맨 위의 "한 칸 ..." 줄)와 코드 모양은 실행할 때마다 다를 수 있다. 막히면 `week03-rule/rule.py`(완성본)를 `my-work/` 에 복사해서 이어 간다.
