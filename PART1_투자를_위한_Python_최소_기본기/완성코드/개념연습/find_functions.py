# 강의안 33쪽 · 라이브러리 안에 무엇이 있는지 찾아보기
import FinanceDataReader as fdr

print(dir(fdr))                 # 안에 들어 있는 이름들

help(fdr.DataReader)            # 이 함수는 뭘 받고 뭘 주나

# 그래서 이렇게 쓸 수 있다는 걸 알게 됩니다 (실행하려면 앞의 # 을 지웁니다)
# fdr.StockListing("KRX")         # 상장 종목 목록 (PART 2)
# fdr.DataReader("KS11")          # 코스피 지수
