import FinanceDataReader as fdr
df = fdr.DataReader("005930", "2025-10-01", "2026-10-02")
today  = df["Close"].iloc[-1]
recent = df["High"].iloc[-21:-1]
high20 = max(recent)
if today > high20:
    signal = "매수 신호"
else:
    signal = "대기"
print(f"현재가 {today:,} / 20일 최고가 {high20:,} → {signal}")
