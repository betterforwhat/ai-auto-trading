import FinanceDataReader as fdr

watchlist = ["005930", "000660", "005380"]      # 삼성전자, SK하이닉스, 현대차

for code in watchlist:                          # 하나씩 꺼내서
    df = fdr.DataReader(code, "2025-10-01", "2026-10-02")
    today  = df["Close"].iloc[-1]
    high20 = max(df["High"].iloc[-21:-1])
    if today > high20:
        print(code, "매수 신호", today)
    else:
        print(code, "대기", today, "/", high20)
