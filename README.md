# AI로 만드는 나만의 투자 시스템 — 실습 저장소

> **처음이면 → [START_HERE.md](START_HERE.md)** (저장소 받기 → 설치 → 0주차 시작). 막히면 → [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

저장소 주소: <https://github.com/betterforwhat/ai-auto-trading>

> 내가 정한 규칙을, 과거에 대 보고, 기계가 어김없이 지키게 만든다. 그리고 그 기록으로 내 판단을 되짚는다.

이 저장소는 위 한 줄을 10주 동안 직접 해 보는 실습 모음입니다. AI(Claude)에게 코드를 맡기되, **무엇을 만들지 정하고 결과를 확인하는 일은 내가 합니다.**

- 모든 실습은 **모의 환경**에서 합니다. 이 저장소에는 실제 돈으로 주문하는 코드가 없습니다.
- 이 과정이 주는 것은 수익이 아니라 **규율과 기록**입니다. 과거 성과는 미래 수익을 보장하지 않습니다.
- 증권사 키가 없어도 전부 됩니다. 주문은 내 컴퓨터 안의 **가상 증권사**가 기본이고, 키움증권은 모의투자 서버만 씁니다.

## 이 저장소의 데이터

`prices.csv` 계열의 일봉 데이터(삼성전자·SK하이닉스·현대차, 약 3년)는 **교육용 예시**입니다. 연습을 위해 정리한 파일이며, 투자 권유나 종목 추천이 아닙니다. 종목과 규칙은 연습용입니다.

## 주차표

주차 폴더는 그 주가 **끝났을 때의 완성 상태**입니다. 앞 주 파일 중 필요한 것은 모두 들어 있어서, 어느 주에서 시작해도 그 폴더만으로 돌아갑니다.

| 주 | 폴더 | 이번 주의 질문 | 가져가는 것 | 핵심 명령 | 걸리는 시간(대략) | 시작 명령 |
|---|---|---|---|---|
| 0 | `week00-setup` | 내가 정한 규칙을 기계가 지키게 하려면 무엇을 직접 만들어야 하나? | 시스템 지도(신호→위험 점검→승인→접수→체결), 환경 준비 | `python hello.py` | 30~60분 | `python tools/start_week.py 0` |
| 1 | `week01-python` | 숫자를 다루는 Python, 어디까지 알아야 하나? | 수익률·이동평균·차트, `breakout_check.py` | `python breakout_check.py` | 1~1.5시간 | `python tools/start_week.py 1` |
| 2 | `week02-data` | 숫자를 직접 가져올 수 있나? 믿어도 되나? | 일봉 창고(`prices.sqlite`), `manifest.json` 지문 | `python build_db.py` | 1~1.5시간 | `python tools/start_week.py 2` |
| 3 | `week03-rule` | "쌀 때 사서 비쌀 때 판다"를 컴퓨터가 알아듣게 쓸 수 있나? | 규칙틀 · `rule.py` · 오늘의 판단 한 줄 | `python rule.py` | 1~1.5시간 | `python tools/start_week.py 3` |
| 4 | `week04-backtest` | 그냥 들고 있는 것보다 나았나? | 성적표 · 거래 장부 · 검산 | `python backtest.py` | 1~1.5시간 | `python tools/start_week.py 4` |
| 5 | `week05-paper-trading` | 회의 중에 신호가 나면 어떻게 되나? | 알림 · 주문 계획서 · 장부 · 첫 모의 체결 | `python plan.py` → `python order.py` | 1.5~2시간 | `python tools/start_week.py 5` |
| 6 | `week06-guardrails` | 수량에 0 을 두 개 더 붙였다면 어디서 멈추나? | 검문소 · 사고 훈련 · STOP 파일 · 리허설 | `python guard.py --drill` | 1.5~2시간 | `python tools/start_week.py 6` |
| 7 | `week07-dashboard` | 3개월 뒤의 내가 이 주문을 왜 냈는지 기억하나? | 운영 화면 · 평일 예약 실행 · 시크릿 노트 | `streamlit run app.py` | 1~1.5시간 | `python tools/start_week.py 7` |
| 8 | `week08-ai-predict` | AI 가 내일 오를지 맞힌다면, 그 말을 어떻게 확인하나? | 예측 실험표 · "너무 좋은 결과는 의심" | `python predict.py` | 1시간 | `python tools/start_week.py 8` |
| 9 | `week09-extend` | 한 가지만 바꾼다면 무엇을 바꾸겠나? | 내가 바꾼 규칙과 결과 한 쪽 · 실전 전환 전 점검표 | (주차 README 참고) | 1.5~2시간 | `python tools/start_week.py 9` |

내 작업은 `my-work/` 에서 합니다. `python tools/start_week.py N` 이 그 주의 시작 상태를 만들어 줍니다(앞 주 완성본 + 그 주에 새로 받는 파일 − 내가 직접 만드는 파일). 주차마다 인쇄용 요약 `따라하기_한장.md` 가 있습니다.

## 시작하는 법

1. [START_HERE.md](START_HERE.md) 로 저장소를 받고 Claude Code 로 폴더를 엽니다.
2. [SETUP.md](SETUP.md) 대로 Python 3.12 와 가상환경을 한 번 준비합니다.
3. 저장소 루트에서 0주차를 시작합니다.
   ```bash
   python tools/check_week.py 0
   python tools/start_week.py 0
   ```
4. 각 주차 폴더의 `README.md` 를 위에서 아래로 따라 칩니다. 주차 README 의 순서는 같습니다: 이번 주의 질문 → 가져가는 것 → 시작 전 확인 → 따라 하기 → 코드 읽기 → 꼭 짚을 함정 → 과제 → 체크리스트 → 다음 주.
5. 한 주를 마치면 저장소 루트에서 확인합니다.
   ```bash
   python tools/check_week.py 1 --dir my-work
   ```
   마지막 줄이 `RESULT: ALL OK` 이면 그 주는 통과입니다. `--dir my-work` 를 빼면 완성본 폴더를 확인하고, 번호 없이 `python tools/check_week.py` 를 치면 0~9주차 완성본을 모두 확인합니다.

과제는 항상 **한 번에 하나만 바꿉니다.** 바꾸기 전에 결과를 예상해 적어 두고, 실행한 뒤 비교합니다.

## 막혔을 때

자세한 증상별 해결은 [TROUBLESHOOTING.md](TROUBLESHOOTING.md) 에 있습니다. 요약:

1. 오류 창을 읽지 말고 **통째로** 복사합니다.
2. Claude 에게 붙여 넣고 이렇게 말합니다.
   ```text
   원인을 쉬운 말로 설명하고 고쳐 줘. 고친 뒤 같은 명령을 다시 실행해서 결과를 보여 줘.
   ```
3. 그래도 안 되면 완성본 폴더(`weekNN-…`)와 비교하거나 그 폴더로 갈아탑니다. 같은 주를 `python tools/start_week.py N` 으로 다시 시작해도 됩니다(내 `my-work/` 는 백업으로 옮겨집니다).
4. `python tools/check_week.py N` 에서 FAIL 이 나온 줄의 파일을 따로 실행해 보면 어디서 멈추는지 보입니다.

## 안전 원칙

- **키는 `.env` 에만.** `.env.example` 을 복사해 만들고 값은 내 손으로 채웁니다. `.env` 는 올라가지 않습니다(`.gitignore`). 코드·대화·캡처 어디에도 키를 붙이지 않습니다.
- **주문은 모의 환경에서만.** 기본은 가상 증권사(`paper`), 키움은 모의투자 서버만 씁니다.
- **멈추고 싶으면** 폴더에 `STOP` 이라는 이름의 빈 파일을 만듭니다(6주차 이후).
- **결과를 의심합니다.** 너무 좋은 결과가 나오면 먼저 틀린 곳을 찾습니다. 수익률 하나만 보지 않고 최대 낙폭, 비용, 기간을 함께 봅니다.
- 실제 돈이 오가는 일은 9주차의 점검표를 모두 통과한 뒤 **스스로 판단**해서 합니다. 이 과정은 투자 자문이 아니며, 어떤 종목이나 규칙도 추천하지 않습니다.

## 저장소 구성

```text
README.md  START_HERE.md  SETUP.md  TROUBLESHOOTING.md  requirements.txt  .env.example  .gitignore
tools/check_week.py          주차별 확인 (--dir my-work 로 내 폴더도)
tools/start_week.py          주차 시작 상태를 my-work/ 에 만든다
.github/workflows/check.yml  자동 확인(GitHub Actions)
week00-setup/ … week09-extend/
```
