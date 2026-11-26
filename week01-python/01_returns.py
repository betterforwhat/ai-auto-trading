"""
01_returns: 수익률을 손으로 계산해 본다 (변수 · List · 함수).

실행: python 01_returns.py
"""
# 삼성전자 최근 5거래일 종가 (교육용 예시 숫자)
closes = [270000, 275000, 269500, 274500, 276000]


def pct_change(old, new):
    """old 에서 new 로 바뀌었을 때 변화율 (0.05 = +5%)."""
    return (new - old) / old


today = closes[-1]            # 마지막 값 = 오늘
yesterday = closes[-2]        # 뒤에서 두 번째 = 어제

print(f"오늘 종가 {today:,}원 · 어제 종가 {yesterday:,}원")
print(f"하루 수익률  {pct_change(yesterday, today):+.2%}")
print(f"5일 수익률   {pct_change(closes[0], today):+.2%}")

# 하루씩 수익률을 쌓아 본다 (for)
daily = []
for i in range(1, len(closes)):
    daily.append(pct_change(closes[i - 1], closes[i]))
print("하루씩      ", [f"{r:+.2%}" for r in daily])

# 함정: -10% 다음에 +10% 가 와도 본전이 아니다
start = 100
after_drop = start * (1 - 0.10)
after_rebound = after_drop * (1 + 0.10)
print(f"100 → -10% → +10% = {after_rebound:.0f}  (본전 100 이 아니다)")
