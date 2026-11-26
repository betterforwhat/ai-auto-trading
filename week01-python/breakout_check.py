"""
breakout_check: "오늘 종가가 직전 20거래일 고가의 최고값을 넘었나?" (20일 고가 돌파 확인)

PART 0 의 첫 규칙을 PART 1 에서 배운 것만으로 써 본다 (변수 · iloc · max · if · for).

실행: python breakout_check.py              세 종목의 마지막 날을 확인
      python breakout_check.py --history    과거에 신호가 며칠이나 났었는지도 센다

이것은 규칙을 눈으로 확인하는 연습이다. 주문은 하지 않는다. 과거 결과는 미래를 보장하지 않는다.
"""
import sys
from pathlib import Path

import pandas as pd

CSV = Path(__file__).resolve().parent / "data" / "prices.csv"
WATCHLIST = ["005930", "000660", "005380"]            # 삼성전자, SK하이닉스, 현대차
NAMES = {"005930": "삼성전자", "000660": "SK하이닉스", "005380": "현대차"}
WINDOW = 20


def check_last_day(df: pd.DataFrame) -> tuple[str, int, int]:
    """마지막 날을 확인해 (판단, 오늘 종가, 20일 최고가) 를 돌려준다."""
    today = df["close"].iloc[-1]
    recent = df["high"].iloc[-WINDOW - 1:-1]          # 오늘을 뺀 직전 20개
    high20 = max(recent)
    verdict = "매수 신호" if today > high20 else "대기"
    return verdict, int(today), int(high20)


def count_history(df: pd.DataFrame) -> tuple[int, int]:
    """처음부터 하루씩 같은 판단을 해 보고 (신호가 난 날 수, 판단한 날 수) 를 센다."""
    closes, highs = df["close"].tolist(), df["high"].tolist()
    signals, days = 0, 0
    for i in range(WINDOW, len(df)):                   # 직전 20일이 모인 날부터
        days += 1
        if closes[i] > max(highs[i - WINDOW:i]):       # 오늘(i)은 빠진다
            signals += 1
    return signals, days


def main() -> None:
    show_history = "--history" in sys.argv
    prices = pd.read_csv(CSV, dtype={"symbol": str})
    print(f"기준일 {prices['date'].max()} (교육용 예시 데이터)")
    for code in WATCHLIST:
        df = prices[prices["symbol"] == code].sort_values("date").reset_index(drop=True)
        verdict, today, high20 = check_last_day(df)
        line = f"{NAMES[code]:<8} 종가 {today:>9,} / 20일 최고가 {high20:>9,} → {verdict}"
        if show_history:
            signals, days = count_history(df)
            line += f"   (과거 {days}일 중 신호 {signals}일, {signals / days:.1%})"
        print(line)


if __name__ == "__main__":
    main()
