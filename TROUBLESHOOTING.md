# 막혔을 때

오류가 나도 당황할 필요 없습니다. 아래에서 증상을 찾고, 없으면 맨 아래의 "Claude 에게 물을 때" 틀을 씁니다.
모든 항목은 **증상 → 원인 → 해결** 순서입니다.

## 1. 가상환경이 안 켜진다 / `python` 을 찾을 수 없다

- **증상**: 터미널 줄 앞에 `(.venv)` 가 없다. `python: command not found`. PowerShell 이 "스크립트를 실행할 수 없다"고 한다.
- **원인**: 터미널을 새로 열면 가상환경이 꺼진다. 또는 가상환경을 아직 안 만들었다. 윈도우 PowerShell 은 실행 정책 때문에 켜는 스크립트를 막는다.
- **해결**: 저장소 루트에서 켠다. 맥 `source .venv/bin/activate`, 윈도우 `.venv\Scripts\Activate.ps1`. 맥에서 `python` 이 없으면 켠 뒤에 다시 쳐 본다(켜기 전에는 `python3`). PowerShell 은 한 번만 `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 를 치고 다시 켠다. `.venv` 폴더가 없으면 [SETUP.md](SETUP.md) 5번부터 한다.

## 2. `ModuleNotFoundError: No module named 'pandas'` (또는 다른 이름)

- **증상**: `ModuleNotFoundError: No module named ...`
- **원인**: 가상환경이 꺼져 있어 내 컴퓨터의 다른 Python 으로 돌고 있거나, 패키지를 아직 설치하지 않았다.
- **해결**: (1) 가상환경을 켠다(1번). (2) 저장소 루트에서 `pip install -r requirements.txt`. (3) `python week00-setup/hello.py` 로 확인한다.

## 3. 한글이 깨진다 / 차트 글자가 네모(□)로 나온다

- **증상**: 차트 제목과 축이 □□□ 로 보인다. 엑셀에서 CSV 의 한글이 깨진다.
- **원인**: 내 컴퓨터에서 차트가 쓸 한글 글꼴을 못 찾았다. 엑셀은 UTF-8 CSV 를 기본으로 읽지 못한다.
- **해결**: `week01-python/03_chart.py` 의 글꼴 줄에 내 컴퓨터에 있는 글꼴(맥 `AppleGothic`, 윈도우 `Malgun Gothic`, 그 밖에 `NanumGothic`)이 들어 있는지 본다. 엑셀로 열 때는 "데이터 → 텍스트/CSV 가져오기"에서 UTF-8 을 고른다(`out/experiments.csv` 는 처음부터 엑셀용 `utf-8-sig` 로 저장된다).

## 4. 파일을 찾을 수 없다 (`FileNotFoundError`, `can't open file`)

- **증상**: `python: can't open file '.../rule.py'`, `FileNotFoundError: prices.csv`
- **원인**: 터미널이 있는 폴더가 틀렸다. 저장소 루트에서 `python rule.py` 를 치면 그 파일은 `week03-rule/` 안에 있어서 못 찾는다. 또는 `my-work/` 에서 따라 하는 중인데 그 파일이 이번 주에 "내가 직접 만드는 파일"이다.
- **해결**: `pwd`(윈도우 `cd`)로 지금 폴더를 본다. 주차 명령은 `cd my-work`(또는 `cd weekNN-…`) 한 뒤에 친다. `tools/` 의 명령은 반대로 저장소 루트에서 친다. 직접 만드는 파일이 없는 것이면 그 주 README 의 걸음대로 만들거나, 완성본 폴더에서 복사한다.

## 5. "키가 없어서 건너뜀"이 나온다

- **증상**: `check_week.py` 에서 `건너뜀 (키가 있을 때만)`. `doctor.py` 나 `collect2.py` 가 키 안내를 하고 끝난다.
- **원인**: 증권사 키(`.env`)가 없다. 의도된 동작이다.
- **해결**: 아무것도 하지 않아도 된다. 키움 모의투자 키가 있는 사람만 `.env.example` 을 `.env` 로 복사해 값을 직접 채운다. 키는 `.env` 에만 쓰고, 코드·대화·캡처 어디에도 붙이지 않는다. 키가 없어도 모든 주차는 가상 증권사와 폴더에 든 일봉(`prices.csv`)으로 끝까지 된다.

## 6. `RESULT: FAIL`

- **증상**: `check_week.py` 나 실습 파일의 마지막 줄이 `RESULT: FAIL`.
- **원인**: 검산이나 점검 줄 하나가 FAIL 이다. 가장 흔한 원인은 파일을 고치다 숫자를 바꾼 것, 앞 주 파일이 빠진 것, 이전 실습이 남긴 `out/` 장부다.
- **해결**: (1) 결과 창에서 `FAIL` 이 찍힌 줄을 찾는다(맨 아래 한 줄만 보지 않는다). (2) 그 줄의 파일 하나만 따로 실행해 어디서 멈추는지 본다. (3) 방금 고친 곳을 되돌려 본다. (4) 5주차 이후는 `out/` 폴더를 지우고 다시 한다(`out/` 은 다시 만들어진다). (5) 그래도 안 되면 아래 틀로 Claude 에게 묻는다. 단, `guard.py`(6주차)가 지금 날짜에서 FAIL 인 것은 오래된 일봉·장 시간 밖이라 막는 것이니 정상일 수 있다.

## 7. 주문 승인 y/n 을 못 눌러서 "거절"됐다

- **증상**: `승인하지 않아 주문하지 않습니다.` 장부에 `DECLINED`. 주문이 하나도 안 나갔다.
- **원인**: `order.py --send` 는 터미널에서 직접 y/n 을 묻는다. 답이 없거나(물어볼 터미널이 없는 곳, Claude 가 대신 실행하는 창) n 이면 안전하게 거절로 처리한다.
- **해결**: 내가 연 터미널에서 직접 치고 `y` 를 입력한다. 연습으로 하루 루틴을 한꺼번에 돌릴 때는 `python run_daily.py 2026-09-28 --no-collect --yes` 처럼 `--yes` 를 내가 직접 적는다(가상 증권사에서만, 검문소는 그대로 거친다). 거절로 기록된 같은 날 주문은 하루 루틴을 다시 돌리면 같은 이름표의 `DECLINED` 가 `FILLED` 로 바뀌며 한 건으로 남는다(5주차 걸음 4~6).

## 8. STOP 파일이 남아서 주문이 안 나간다

- **증상**: `[1 정지 확인] FAIL  STOP 파일이 있습니다.` 하루 루틴이 첫 줄에서 멈춘다. 검문소 `STOP` 줄이 FAIL.
- **원인**: 6주차 연습에서 비상 정지용으로 만든 빈 파일 `STOP` 이 폴더에 남아 있다. 의도된 안전장치다.
- **해결**: 그 폴더에서 지운다. 맥·리눅스 `rm STOP`, 윈도우 PowerShell `Remove-Item STOP`. `my-work/` 와 `weekNN-…/` 는 폴더마다 따로이니 지금 쓰는 폴더에서 지운다.

## 9. streamlit 이 "포트 사용 중"이라고 한다

- **증상**: `Port 8501 is already in use`.
- **원인**: 이전에 켠 운영 화면(`streamlit run app.py`)이 아직 떠 있다.
- **해결**: 먼저 켜 둔 터미널에서 `Ctrl+C` 로 끈다. 어느 터미널인지 모르면 다른 포트로 띄운다: `streamlit run app.py --server.port 8502`. 브라우저는 터미널에 뜨는 `Local URL` 주소로 연다.

## Claude 에게 물을 때

오류 창을 일부만 자르지 말고 **통째로** 붙입니다. 아래 틀에서 대괄호 다섯 칸을 채웁니다.

```text
[무엇을] 5주차 python order.py 2026-09-28 --send 를 실행했다
[언제부터] 방금부터. 어제까지는 됐다 / 처음부터 안 됐다
[오류] (오류 창 전체를 여기에 붙여 넣기)
[환경] 맥 / 윈도우, Python 버전, my-work/ 에서 실행했는지 완성본 폴더에서 했는지
[확인한 것] 가상환경은 켰다, 폴더는 맞다, out/ 은 지웠다 ...

원인을 설명하고 고쳐 줘. 고친 뒤 다시 실행해서 결과 창을 보여 줘.
```

주의: **키·토큰·계좌번호는 붙이지 않습니다.** 오류 창에 키가 보이면 그 부분을 `***` 로 가리고 붙입니다. Claude 가 한 말이 아니라 다시 실행한 **결과 창**을 내 눈으로 확인합니다.

## 완성본으로 갈아타기

내 `my-work/` 를 고치다 길을 잃었다면 그 주의 완성본에서 이어 가면 됩니다.

1. 지금 `my-work/` 는 남겨 둡니다(나중에 비교용).
2. 같은 주를 새로 시작하면 이전 것은 자동으로 `my-work_backup_날짜시각/` 으로 옮겨집니다.
   ```bash
   python tools/start_week.py N
   ```
3. 직접 만들어야 하는 파일만 완성본에서 복사하고 이어 갑니다. 예: 3주차의 `rule.py`.
   ```bash
   cp week03-rule/rule.py my-work/rule.py          # 윈도우: copy week03-rule\rule.py my-work\rule.py
   ```
4. 비교만 하고 싶다면 `diff my-work/rule.py week03-rule/rule.py` (윈도우는 `fc`). 또는 Claude 에게 "두 파일의 차이를 설명해 줘"라고 한다.
5. 다음 주도 `python tools/start_week.py N+1` 로 시작하면 앞 주의 **완성본**이 바탕이 되므로 내 파일이 틀렸어도 영향이 없습니다.
