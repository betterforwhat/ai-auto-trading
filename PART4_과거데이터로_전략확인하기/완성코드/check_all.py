"""
check_all: 지금 내 폴더가 어디까지 되는지 한 번에 본다. 주문은 한 건도 나가지 않는다 (전부 임시 장부·가상 증권사).

사용  python check_all.py          PART 3~8 전부
      python check_all.py 4        PART 4 까지만
"""
import subprocess
import sys
import time

STEPS = [
    (3, "규칙        rule.py", ["rule.py"]),
    (4, "과거 시험   backtest.py", ["backtest.py"]),
    (5, "오늘의 계획 plan.py (2026-09-28 아침이라고 치고)", ["plan.py", "2026-09-28"]),
    (6, "사고 훈련   guard.py --drill", ["guard.py", "--drill"]),
    (6, "리허설      rehearsal.py (하루씩 다시 살기 = 백테스트)", ["rehearsal.py"]),
    (7, "운영 화면   app.py (문법만 확인)", ["-c", "import ast; ast.parse(open('app.py', encoding='utf-8').read())"]),
    (8, "AI 예측     predict.py", ["predict.py"]),
]


def main() -> int:
    upto = int(sys.argv[1]) if len(sys.argv) > 1 else 9
    print(f"═══ check_all · PART {upto} 까지" if upto < 9 else "═══ check_all · 전체")
    fails = 0
    for part, name, args in STEPS:
        if part > upto:
            continue
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, *args], capture_output=True, text=True)
        ok = r.returncode == 0
        fails += not ok
        last = (r.stdout.strip().splitlines() or [r.stderr.strip()[-120:]])[-1]
        print(f"  PART {part}  {name:<46} {'OK  ' if ok else 'FAIL'} {time.monotonic() - t0:>5.1f}s  {'' if ok else last}")
    print("RESULT:", "ALL OK" if not fails else f"FAIL {fails}건 → 해당 파일을 따로 실행해 결과 창을 Claude 에게 붙여 넣으세요")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
