# 강의안 26쪽 · Dict 에서 이름표로 꺼내기
prices = {
    "삼성전자":   276000,
    "SK하이닉스": 1842000,
    "현대차":     347000,
}

print(prices["SK하이닉스"])     # 이름표로 꺼내기
prices["삼성전자"] = 277000     # 값 바꾸기
prices["NAVER"] = 215000        # 없던 이름표면 새로 추가
print(prices)

# 마지막 줄은 일부러 내는 오류입니다. 없는 이름표를 부르면 KeyError 가 납니다.
print(prices["카카오"])
