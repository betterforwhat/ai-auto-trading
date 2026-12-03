import FinanceDataReader as fdr
import matplotlib.pyplot as plt   # 차트 라이브러리

df = fdr.DataReader("005930",
                    "2025-10-01",
                    "2026-10-02")

df["Close"].plot(figsize=(12, 5))   # 종가 열을 선으로
plt.savefig("samsung_close.png")     # 파일로 저장

# 실행 후 폴더에 PNG 가 생깁니다
print(f"저장 완료: samsung_close.png ({len(df)}행)")
