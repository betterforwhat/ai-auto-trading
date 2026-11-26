"""
start_week: N주차를 시작할 때 `my-work/` 폴더에 그 주의 "시작 상태"를 만든다.

사용  python tools/start_week.py 3      my-work/ 에 3주차 시작 상태를 만든다 (저장소 어디서 실행해도 된다)
      그 뒤 my-work/ 에서 강의안(README)을 따라 한다.
      python tools/check_week.py 3 --dir my-work    내 폴더가 그 주까지 되는지 확인
      막히면 weekNN-…/ (완성본)과 비교하거나 그 폴더로 갈아탄다.

시작 상태 = (N-1)주차 완성 폴더 + N주차에 새로 받는 파일 − N주차에 내가 직접 만드는 파일
이미 my-work/ 가 있으면 지우지 않고 my-work_backup_날짜시각/ 으로 옮겨 둔다.
주문은 한 건도 나가지 않는다. 파일을 복사할 뿐이다.
"""
import datetime as dt
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOLDERS = {
    0: "week00-setup", 1: "week01-python", 2: "week02-data", 3: "week03-rule", 4: "week04-backtest",
    5: "week05-paper-trading", 6: "week06-guardrails", 7: "week07-dashboard", 8: "week08-ai-predict",
    9: "week09-extend",
}

# ───────────────────────────────────────────────────────────────────────────
# 주차별 목록 (각 주차 README 의 "## 시작 전 확인" 두 칸과 같아야 한다)
#   NEW   N주차 폴더에서 새로 받는 파일·폴더 (앞 주 완성본 위에 덮어쓴다)
#   MINE  내가 직접 만드는 파일 (시작 상태에서는 뺀다. 막히면 완성본에서 복사한다)
# ───────────────────────────────────────────────────────────────────────────
WEEKS = {
    0: {"NEW": ["hello.py"], "MINE": []},
    1: {"NEW": ["01_returns.py", "02_moving_average.py", "03_chart.py", "04_function_names.py",
                "breakout_check.py", "data"], "MINE": []},
    2: {"NEW": ["build_db.py", "collect2.py", "doctor.py", "kiwoom_client.py", "watchlist.csv", "prices.csv"],
        "MINE": ["manifest.json", "prices.sqlite"]},
    3: {"NEW": ["settings.py", "cost.py", "규칙틀.md", "collect2.py", "doctor.py", "kiwoom_client.py",
                "watchlist.csv", "prices.csv", "manifest.json", "prices.sqlite"], "MINE": ["rule.py"]},
    4: {"NEW": ["rule.py", "backtest.py"], "MINE": []},
    5: {"NEW": ["plan.py", "notify.py", "broker.py", "order.py", "ledger.py", "guard.py", "run_daily.py"], "MINE": []},
    6: {"NEW": ["rehearsal.py"], "MINE": []},
    7: {"NEW": ["app.py", ".streamlit", "schedule"], "MINE": []},
    8: {"NEW": ["predict.py"], "MINE": []},
    9: {"NEW": ["experiment.py", "실험기록_양식.md", "실전전환_점검표.md"], "MINE": []},
}

SKIP = {"README.md", "따라하기_한장.md", "prompts", "out", "__pycache__", "STOP", ".DS_Store"}


def copy_item(src: Path, dst: Path) -> None:
    if src.is_dir():
        shutil.copytree(src, dst, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(*SKIP))
    else:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def main() -> int:
    try:
        week = int(sys.argv[1])
        assert week in FOLDERS
    except (IndexError, ValueError, AssertionError):
        print("사용법: python tools/start_week.py N   (N = 0~9)")
        return 2

    work = ROOT / "my-work"
    if work.exists():
        backup = ROOT / f"my-work_backup_{dt.datetime.now():%Y%m%d_%H%M%S}"
        work.rename(backup)
        print(f"기존 my-work/ 를 {backup.name}/ 로 옮겨 두었습니다. (내 파일은 지우지 않았습니다)")
    work.mkdir()

    if week > 0:                                              # (N-1)주차 완성 폴더
        prev = ROOT / FOLDERS[week - 1]
        for item in sorted(prev.iterdir()):
            if item.name not in SKIP:
                copy_item(item, work / item.name)
    cur = ROOT / FOLDERS[week]
    for name in WEEKS[week]["NEW"]:                           # N주차에 새로 받는 파일
        copy_item(cur / name, work / name)
    for name in WEEKS[week]["MINE"]:                          # 내가 직접 만드는 파일은 뺀다
        target = work / name
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()

    print(f"═══ start_week · {week}주차 시작 상태 → my-work/")
    for item in sorted(work.iterdir()):
        print(f"  {item.name}{'/' if item.is_dir() else ''}")
    mine = WEEKS[week]["MINE"]
    if mine:
        print(f"\n내가 직접 만드는 파일: {', '.join(mine)}  (강의안의 걸음을 따라 만듭니다. 막히면 {FOLDERS[week]}/ 에서 복사)")
    print(f"\n다음: cd my-work  →  {FOLDERS[week]}/README.md 의 '따라 하기'를 따라 합니다.")
    print(f"확인: python tools/check_week.py {week} --dir my-work")
    return 0


if __name__ == "__main__":
    sys.exit(main())
