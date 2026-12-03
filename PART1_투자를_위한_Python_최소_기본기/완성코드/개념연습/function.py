# 강의안 31쪽 · 함수로 묶어 두고 불러 쓰기
def moving_average(prices, n):      # 이름(입력1, 입력2):
    recent = prices[-n:]                # 뒤에서 n개
    return sum(recent) / n            # 결과 내보내기

closes = [270000, 275000, 269500, 274500, 276000]

print(moving_average(closes, 5))    # 부르기 = 상자에 넣기

ma5 = moving_average(closes, 5)     # 결과를 변수에 담기
if closes[-1] > ma5:
    print("평균 위")
