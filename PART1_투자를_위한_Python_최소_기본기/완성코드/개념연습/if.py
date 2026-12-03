# 강의안 27쪽 · 조건이 맞을 때만 실행하기
price  = 276000
target = 250000          # 이 가격 이상이면 사기로 했다

if price >= target:
    print("매수")          # 조건이 맞을 때만 실행 (공백 4칸)
else:
    print("대기")          # 아니면 이쪽

# 조건을 여러 개 이어 붙일 수도 있습니다
if price >= target and price < 300000:
    print("매수 · 아직 안 비쌈")
