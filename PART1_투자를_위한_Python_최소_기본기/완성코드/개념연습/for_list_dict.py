# 강의안 29쪽 · List 와 Dict 를 돌릴 때의 차이
# List 를 돌리면 → 값이 하나씩
codes = ["005930", "000660", "005380"]
for code in codes:
    print(code)

# Dict 를 돌리면 → 이름표(키)가 하나씩
prices = {"삼성전자": 276000, "SK하이닉스": 1842000}
for name in prices:
    print(name, prices[name])        # 값은 이름표로 꺼냄

# 이름표와 값을 한 번에 받기 → .items()
for name, price in prices.items():
    print(name, price)
