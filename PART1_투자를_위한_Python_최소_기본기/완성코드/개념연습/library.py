# 강의안 32쪽 · 남이 만든 함수를 가져다 쓰기 (인터넷 연결 필요)
import FinanceDataReader as fdr     # 가져와서 fdr 이라고 부르겠다

# fdr 안에 DataReader 라는 함수가 들어 있습니다
# 입력: 종목코드, 시작일, 끝일 → 출력: 가격표
df = fdr.DataReader("005930", "2026-09-28", "2026-10-02")

# 쓰기 전에 확인: 끝 날짜(10-02)가 포함되나?
print(len(df))
print(df.index[-1])
