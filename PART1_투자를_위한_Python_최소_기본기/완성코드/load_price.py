import FinanceDataReader as fdr

df = fdr.DataReader("005930",            # 종목코드
                    "2025-10-01",         # 시작일
                    "2026-10-02")         # 끝일

print(df.shape)       # (행 수, 열 수)
print(df.head())      # 앞 5행
print(df.tail(3))     # 뒤 3행
