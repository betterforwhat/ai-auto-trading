"""
02_moving_average: CSV 를 읽어 표(DataFrame)로 만들고 이동평균을 구한다.

실행: python 02_moving_average.py [종목코드]      (기본 005930 삼성전자)
"""
import sys
from pathlib import Path

import pandas as pd

CSV = Path(__file__).resolve().parent / "data" / "prices.csv"
NAMES = {"005930": "삼성전자", "000660": "SK하이닉스", "005380": "현대차"}

code = sys.argv[1] if len(sys.argv) > 1 else "005930"

df = pd.read_csv(CSV, dtype={"symbol": str})           # 종목코드는 앞의 0 을 지키려고 글자로 읽는다
df = df[df["symbol"] == code].sort_values("date").reset_index(drop=True)
if df.empty:
    sys.exit(f"{code} 종목이 data/prices.csv 에 없습니다. 005930 · 000660 · 005380 중 하나를 쓰세요.")

print(f"{NAMES.get(code, code)} ({code})  {df.shape[0]}거래일  {df['date'].iloc[0]} ~ {df['date'].iloc[-1]}")

df["ma5"] = df["close"].rolling(5).mean()               # 5일 이동평균
df["ma20"] = df["close"].rolling(20).mean()             # 20일 이동평균

print(df[["date", "close", "ma5", "ma20"]].tail(5).round(1).to_string(index=False))

last = df.iloc[-1]
position = "위" if last["close"] > last["ma20"] else "아래"
print(f"\n마지막 날 종가 {last['close']:,.0f}원은 20일 평균 {last['ma20']:,.0f}원 {position}에 있다.")
print(f"20일 평균은 앞 19일이 비어 있어서(NaN) 처음 {df['ma20'].isna().sum()}행은 값이 없다.")
