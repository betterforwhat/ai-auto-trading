import FinanceDataReader as fdr
df = fdr.DataReader("005930", "2025-10-01", "2026-10-02")
close = df["Close"]                     # 종가 열
first = close.iloc[0]                   # 1년 전 종가
last  = close.iloc[-1]                  # 오늘 종가
ret   = (last / first - 1) * 100        # 수익률(%)

peak = close.cummax()                    # 그날까지의 최고 종가 (pandas 함수)
drawdown = (close / peak - 1) * 100     # 고점 대비 몇 % 빠졌나
mdd = drawdown.min()                     # 가장 많이 빠진 날

print(f"{first:,}원 → {last:,}원  수익률 {ret:.1f}%")
print(f"최대 낙폭 {mdd:.1f}%")
