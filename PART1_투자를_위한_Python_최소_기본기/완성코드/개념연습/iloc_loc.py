# 강의안 37쪽 · 표에서 번호로, 이름표로 꺼내기 (인터넷 연결 필요)
import FinanceDataReader as fdr

df = fdr.DataReader("005930", "2025-10-01", "2026-10-02")

# 번호로 꺼내기 · iloc  (List 와 같은 규칙)
print(df["Close"].iloc[-1])          # 마지막 줄 = 오늘 종가
print(df["Close"].iloc[-5:])         # 뒤에서 5줄 = 최근 5일
print(df.iloc[-1])                   # 열을 안 고르면 마지막 줄 전체

# 이름표(날짜)로 꺼내기 · loc  (Dict 와 같은 규칙)
print(df.loc["2026-06-18", "Close"])   # 그날의 종가
print(df.index[-1])                  # 마지막 줄의 이름표 = 마지막 날짜
