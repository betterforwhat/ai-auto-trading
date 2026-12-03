# 강의안 25쪽 · List 를 잘라 쓰기
closes = [270000, 275000, 269500, 274500, 276000]

print(closes[1:3])       # 자리 1부터 3 직전까지 → 자리 1, 2
print(closes[-3:])       # 뒤에서 3개 (최근 3일)
print(closes[:2])        # 앞에서 2개

print(max(closes))       # 가장 높은 값
print(sum(closes) / len(closes))     # 평균 = 합계 ÷ 개수
