# 강의안 28쪽 · 종목마다 같은 판단을 되풀이하기
prices  = {"삼성전자": 276000, "SK하이닉스": 1842000, "현대차": 347000}
targets = {"삼성전자": 250000, "SK하이닉스": 2000000, "현대차": 300000}

for name in prices:              # 이름표를 하나씩 꺼내서
    price  = prices[name]
    target = targets[name]
    if price >= target:          # 종목마다 같은 판단
        print(name, "매수")
    else:
        print(name, "대기")
