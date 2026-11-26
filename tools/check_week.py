"""
check_week: 지금 내 폴더가 그 주차까지 되는지 한 번에 본다. 주문은 한 건도 나가지 않는다 (전부 임시 장부·가상 증권사).

사용  python tools/check_week.py 2        2주차까지 확인 (저장소 어디서 실행해도 된다)
      python tools/check_week.py          0~9 전부
      python tools/check_week.py 4 --dir my-work    내 작업 폴더(my-work/)를 4주차 기준으로 확인
                                                    (폴더 하나에 그 주 파일이 다 있다고 보고 거기서 전부 돌린다)

규칙
  - --dir 를 주면 그 폴더 하나에서 전부 돌린다(내 작업 폴더 my-work/ 용).
  - 0~2주차 실행 파일은 자기 주차 폴더에서 돌린다 (연습 파일이라 다음 주차 폴더로 옮겨 가지 않는다).
  - 3주차부터는 폴더가 누적이라, N주차 폴더에서 3~N주차 목록을 돌린다.
  - 키·네트워크가 필요한 것은 건너뛰고 "키가 있을 때만" 이라고 찍는다.
  - 아직 없는 파일(또는 폴더)은 "아직 없음" 이라고만 찍고 FAIL 로 세지 않는다.
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = {
    0: "week00-setup", 1: "week01-python", 2: "week02-data", 3: "week03-rule", 4: "week04-backtest",
    5: "week05-paper-trading", 6: "week06-guardrails", 7: "week07-dashboard", 8: "week08-ai-predict",
    9: "week09-extend",
}
LOCAL_WEEKS = {0, 1, 2}     # 이 주차들의 실행 파일은 자기 폴더에서 돌린다

SKIP_KEY = "키가 있을 때만"

# (주차, 이름, 실행 인자, 필요한 파일들(없으면 '아직 없음'), 건너뛰는 이유)
# 3~8주차 목록은 원본 check_all.py 의 STEPS 와 같다.
STEPS = [
    (0, "환경 점검   hello.py", ["hello.py"], ["hello.py"], None),
    (1, "수익률      01_returns.py", ["01_returns.py"], ["01_returns.py"], None),
    (1, "이동평균    02_moving_average.py", ["02_moving_average.py"], ["02_moving_average.py"], None),
    (1, "차트        03_chart.py", ["03_chart.py"], ["03_chart.py"], None),
    (1, "돌파 확인   breakout_check.py", ["breakout_check.py"], ["breakout_check.py"], None),
    (1, "함수 이름   04_function_names.py", ["04_function_names.py"], ["04_function_names.py"], None),
    (2, "지문 대조   manifest.json ↔ prices.csv",
     ["-c", "import hashlib, json; m = json.load(open('manifest.json', encoding='utf-8')); "
            "h = hashlib.sha256(open('prices.csv', 'rb').read()).hexdigest()[:16]; "
            "assert h == m['csv_sha256'], (h, m['csv_sha256']); print('csv_sha256', h)"],
     ["manifest.json", "prices.csv"], None),
    (2, "일봉 창고   build_db.py --check (키 없이 CSV 로)", ["build_db.py", "--check"], ["build_db.py"], None),
    (2, "키움 점검   doctor.py kiwoom", ["doctor.py", "kiwoom"], ["doctor.py"], SKIP_KEY),
    (2, "키움 수집   collect2.py", ["collect2.py"], ["collect2.py"], SKIP_KEY),
    (3, "규칙        rule.py", ["rule.py"], ["rule.py"], None),
    (4, "과거 시험   backtest.py", ["backtest.py"], ["backtest.py"], None),
    (5, "오늘의 계획 plan.py (2026-09-28 아침이라고 치고)", ["plan.py", "2026-09-28"], ["plan.py"], None),
    (6, "사고 훈련   guard.py --drill", ["guard.py", "--drill"], ["guard.py"], None),
    (6, "리허설      rehearsal.py (하루씩 다시 살기 = 백테스트)", ["rehearsal.py"], ["rehearsal.py"], None),
    (7, "운영 화면   app.py (문법만 확인)",
     ["-c", "import ast; ast.parse(open('app.py', encoding='utf-8').read())"], ["app.py"], None),
    (8, "AI 예측     predict.py", ["predict.py"], ["predict.py"], None),
    (9, "실험 도구   experiment.py (기본 예시: 손절 폭 0.10 → 0.15)", ["experiment.py"], ["experiment.py"], None),
]


def run_week(week: int, work: Path | None = None) -> tuple[int, int, int]:
    """N주차를 확인해 (OK, FAIL, 아직 없음/건너뜀) 개수를 돌려준다."""
    folder = work or ROOT / FOLDERS[week]
    print(f"═══ check_week · {week}주차 ({work.name if work else FOLDERS[week]})")
    ok = fail = other = 0
    steps = [s for s in STEPS if (s[0] <= week if week in LOCAL_WEEKS else 3 <= s[0] <= week)]
    for part, name, args, needs, skip in steps:
        home = ROOT / FOLDERS[part] if (part in LOCAL_WEEKS and not work) else folder
        label = f"  {part}주차  {name:<52}"
        missing = [n for n in needs if not (home / n).exists()]
        if missing:
            print(f"{label} 아직 없음 ({missing[0]})")
            other += 1
            continue
        if skip:
            print(f"{label} 건너뜀 ({skip})")
            other += 1
            continue
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, *args], cwd=home, capture_output=True, text=True)
        good = r.returncode == 0
        ok += good
        fail += not good
        tail = (r.stdout.strip().splitlines() or [""])[-1] if good else \
               (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or ["(출력 없음)"])[-1][:120]
        print(f"{label} {'OK  ' if good else 'FAIL'} {time.monotonic() - t0:>5.1f}s  {'' if good else tail}")
    if not steps:
        print("  (이 주차는 실행할 코드 목록이 없습니다)")
    print(f"  → OK {ok} · FAIL {fail} · 아직 없음/건너뜀 {other}")
    print("RESULT:", "ALL OK" if not fail else f"FAIL {fail}건 → 해당 파일을 따로 실행해 결과 창을 Claude 에게 붙여 넣으세요")
    return ok, fail, other


def main() -> int:
    args = sys.argv[1:]
    work = None
    if "--dir" in args:
        i = args.index("--dir")
        try:
            work = Path(args[i + 1]).resolve()
            del args[i:i + 2]
            assert work.is_dir()
        except (IndexError, AssertionError):
            print("사용법: python tools/check_week.py N --dir 폴더   (폴더가 있어야 합니다. 예: my-work)")
            return 2
    if args:
        try:
            week = int(args[0])
            assert week in FOLDERS
        except (ValueError, AssertionError):
            print("사용법: python tools/check_week.py N [--dir 폴더]   (N = 0~9)")
            return 2
        return 1 if run_week(week, work)[1] else 0
    if work:
        print("--dir 는 주차 번호와 함께 씁니다. 예: python tools/check_week.py 4 --dir my-work")
        return 2
    fails = sum(run_week(w)[1] for w in FOLDERS)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
