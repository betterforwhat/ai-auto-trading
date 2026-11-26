# 준비하기 (Python 3.12 · 편집기 · 가상환경)

한 번만 하면 됩니다. 20~30분 걸립니다. 끝나면 `python week00-setup/hello.py` 가 "준비 완료"로 끝나야 합니다.

## 1. 필요한 것

| 필요한 것 | 설명 |
|---|---|
| Python 3.12 | 이 과정의 기준 버전입니다 |
| 편집기 | **VS Code**(무료) 또는 **Claude Code** 중 하나 이상 |
| 터미널 | 맥은 Terminal, 윈도우는 PowerShell |
| git (선택) | 저장소를 받을 때. 없으면 GitHub 에서 ZIP 으로 받아도 됩니다 |

## 2. Python 3.12 설치

**맥**
```bash
python3 --version              # 3.12 이상이면 건너뜁니다
brew install python@3.12       # Homebrew 가 있을 때. 없으면 python.org 의 설치 파일을 받습니다
```

**윈도우**
1. [python.org](https://www.python.org/downloads/) 에서 Python 3.12 설치 파일을 받아 실행합니다.
2. 첫 화면 아래의 **"Add python.exe to PATH"** 에 꼭 체크합니다.
3. 새 PowerShell 을 열어 확인합니다.
   ```powershell
   py --version
   ```

## 3. 편집기

- **VS Code**: [code.visualstudio.com](https://code.visualstudio.com/) 에서 설치하고, 확장 "Python"(Microsoft)을 설치합니다. 메뉴의 "폴더 열기"로 이 저장소를 열고, 메뉴 "터미널 → 새 터미널"로 터미널을 엽니다.
- **Claude Code**: [Claude Code 설치 안내](https://docs.claude.com/en/docs/claude-code/overview)를 따라 설치한 뒤 이 저장소 폴더에서 실행합니다. 코드를 대신 쓰게 시킬 수 있지만, **결과를 내 눈으로 확인하는 일은 내가 합니다.**

## 4. 저장소 받기

```bash
git clone https://github.com/betterforwhat/ai-auto-trading.git
cd ai-auto-trading
```
(git 이 없으면 GitHub 의 "Code → Download ZIP" 으로 받아 압축을 풀고, 그 폴더에서 터미널을 엽니다.)

## 5. 가상환경 만들고 패키지 설치

가상환경은 이 과정 전용 Python 방입니다. 다른 프로그램과 패키지가 섞이지 않습니다. **저장소 루트**에서 합니다.

**맥**
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**윈도우 (PowerShell)**
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
PowerShell 이 "스크립트를 실행할 수 없다"고 하면 한 번만 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 를 치고 다시 켭니다. 그래도 안 되면 `.venv\Scripts\activate.bat` 를 cmd 에서 씁니다.

가상환경이 켜지면 터미널 줄 앞에 `(.venv)` 가 보입니다. **터미널을 새로 열 때마다** 다시 켜야 합니다(맥 `source .venv/bin/activate`, 윈도우 `.venv\Scripts\Activate.ps1`).

설치되는 패키지는 `pandas` · `matplotlib` · `requests` · `python-dotenv` · `streamlit` · `scikit-learn` 여섯 개입니다. 몇 분 걸릴 수 있습니다.

## 6. 확인

```bash
python week00-setup/hello.py
python tools/check_week.py 0
```

둘 다 성공하면 준비 끝입니다. 이제 [week00-setup/README.md](week00-setup/README.md) 로 갑니다.

## 문제가 생기면

| 증상 | 확인할 것 |
|---|---|
| `python` 을 찾을 수 없다 | 맥은 `python3`, 윈도우는 `py` 로 쳐 봅니다. 가상환경을 켠 뒤에는 `python` 이 됩니다 |
| `No module named pandas` | 가상환경을 켜지 않았거나 `pip install -r requirements.txt` 를 안 했습니다 |
| 한글이 깨진다 (차트) | 1주차 README 의 차트 글꼴 안내를 봅니다 |
| 그래도 안 된다 | 오류 창을 통째로 Claude 에게 붙여 넣고 원인과 해결을 물어봅니다 |

키(증권사 앱키 등)는 지금 필요 없습니다. 2주차의 선택 실습과 5주차 이후에 `.env` 에만 넣습니다.
