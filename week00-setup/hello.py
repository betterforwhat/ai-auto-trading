"""
hello: 내 컴퓨터가 이 강의를 따라올 준비가 됐는지 점검한다. 키도 네트워크도 필요 없다.

실행: python hello.py
확인하는 것: ① 파이썬 버전 ② 패키지 6개 import ③ 폴더에 파일을 쓸 수 있나
"""
import importlib
import sys
import tempfile
from pathlib import Path

# 요구사항 (import 이름, 설치 이름)
PACKAGES = [
    ("pandas", "pandas"),
    ("matplotlib", "matplotlib"),
    ("requests", "requests"),
    ("dotenv", "python-dotenv"),
    ("streamlit", "streamlit"),
    ("sklearn", "scikit-learn"),
]


def line(ok: bool, name: str, detail: str) -> bool:
    print(f"  {'OK  ' if ok else 'FAIL'} {name:<14} {detail}")
    return ok


def main() -> int:
    print("═══ hello · 환경 점검")
    results = []

    v = sys.version_info
    results.append(line(v >= (3, 10), "Python", f"{v.major}.{v.minor}.{v.micro}"
                        + ("" if v >= (3, 10) else "  → 3.12 를 권장합니다 (SETUP.md)")))

    for module, pip_name in PACKAGES:
        try:
            m = importlib.import_module(module)
            results.append(line(True, pip_name, f"import 됨 (버전 {getattr(m, '__version__', '?')})"))
        except ImportError:
            results.append(line(False, pip_name, f"없음 → pip install {pip_name}  (또는 pip install -r requirements.txt)"))

    try:
        probe = Path(tempfile.mkdtemp(dir=Path(__file__).resolve().parent)) / "probe.txt"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        probe.parent.rmdir()
        results.append(line(True, "폴더 쓰기", "이 폴더에 파일을 만들고 지울 수 있음"))
    except OSError as e:
        results.append(line(False, "폴더 쓰기", f"실패: {e}"))

    if all(results):
        print("\n준비 완료. 1주차로 넘어가세요.")
        return 0
    print("\nFAIL 이 있습니다. 위의 안내대로 고친 뒤 다시 실행하세요. 안 풀리면 이 화면을 통째로 Claude 에게 붙여 넣으세요.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
