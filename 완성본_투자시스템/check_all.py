"""
check_all: 지금 내 폴더가 어디까지 되는지 한 번에 본다. 주문은 한 건도 나가지 않는다 (전부 임시 장부·연습 계좌).

사용  python check_all.py          전부 (PART 3~8 에서 만든 것 + 창구 시험)
      python check_all.py 4        PART 4 까지만

마지막 줄 '창구 시험'은 tests 폴더의 시험이다. 가짜 서버로 가상 · 모의 · 실전 창구와 실전 안전장치를 본다 (네트워크 · 키 필요 없음).
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent      # 어느 폴더에서 불러도 이 폴더에서 돌린다

STEPS = [
    (3, "규칙        rule.py", ["rule.py"]),
    (4, "과거 시험   backtest.py", ["backtest.py"]),
    (5, "오늘의 계획 plan.py (2026-09-28 아침이라고 치고)", ["plan.py", "2026-09-28"]),
    (6, "사고 훈련   guard.py --drill", ["guard.py", "--drill"]),
    (6, "리허설      rehearsal.py (하루씩 다시 살기 = 백테스트)", ["rehearsal.py"]),
    (7, "운영 화면   app.py (문법만 확인)", ["-c", "import ast; ast.parse(open('app.py', encoding='utf-8').read())"]),
    (8, "AI 예측     predict.py", ["predict.py"]),
    (9, "창구 시험   tests (가상 · 모의 · 실전 · 안전장치)", ["-m", "unittest", "discover", "-s", "tests"]),
]


def main() -> int:
    upto = int(sys.argv[1]) if len(sys.argv) > 1 else 9
    print(f"═══ check_all · PART {upto} 까지" if upto < 9 else "═══ check_all · 전체")
    fails = 0
    for part, name, args in STEPS:
        if part > upto:
            continue
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, *args], capture_output=True, text=True, cwd=ROOT)
        ok = r.returncode == 0
        fails += not ok
        last = ((r.stdout.strip() or r.stderr.strip()[-200:]).splitlines() or [""])[-1]
        print(f"  PART {part}  {name:<46} {'OK  ' if ok else 'FAIL'} {time.monotonic() - t0:>5.1f}s  {'' if ok else last}")
    print("RESULT:", "ALL OK" if not fails else f"FAIL {fails}건 → 해당 파일을 따로 실행해 결과 창을 Claude 에게 붙여 넣으세요")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
