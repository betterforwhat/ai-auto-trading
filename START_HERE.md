# 처음 시작하기

이 파일을 위에서 아래로 한 번 따라 하면 0주차를 시작할 수 있습니다. 모든 실습은 **모의 환경**에서만 합니다. 실제 돈으로 주문하는 코드는 없고, 과거 성과는 미래 수익을 보장하지 않습니다.

## 1. 저장소 받기 (둘 중 하나)

**ZIP 으로 받기 (git 이 없어도 됩니다)**

1. <https://github.com/betterforwhat/ai-auto-trading> 를 엽니다.
2. 초록색 `Code` 버튼 → `Download ZIP`.
3. 내려받은 `ai-auto-trading-main.zip` 의 압축을 풉니다. 바탕화면 같은 찾기 쉬운 곳에 두고, 폴더 이름의 한글·공백이 없는 경로가 좋습니다.

**git 으로 받기**

```bash
git clone https://github.com/betterforwhat/ai-auto-trading.git
cd ai-auto-trading
```

## 2. Claude Code 로 폴더 열기

Claude 앱의 **Code 탭**에서 "폴더 열기"를 눌러 위에서 받은 `ai-auto-trading` 폴더를 고릅니다. 이 폴더가 앞으로 모든 명령을 치는 자리(저장소 루트)입니다. 코드를 대신 써 달라고 시킬 수 있지만, **무엇을 만들지 정하고 결과를 확인하는 일은 내가 합니다.**

## 3. 설치는 한 번만

[SETUP.md](SETUP.md) 의 순서대로 Python 3.12, 가상환경, 패키지를 준비합니다. 터미널을 새로 열 때마다 가상환경을 켜야 합니다(줄 앞에 `(.venv)` 가 보이면 켜진 것입니다).

## 4. 준비가 됐는지 확인하고, 0주차 시작

저장소 루트에서 차례로 칩니다.

```bash
python tools/check_week.py 0
python tools/start_week.py 0
```

- 첫 줄: 마지막에 `RESULT: ALL OK` 가 나오면 준비 끝입니다.
- 둘째 줄: `my-work/` 폴더를 만들고 0주차의 시작 상태를 넣습니다. 이미 `my-work/` 가 있으면 지우지 않고 `my-work_backup_날짜시각/` 으로 옮겨 둡니다.

이제 [week00-setup/README.md](week00-setup/README.md) 를 열고 위에서 아래로 따라 칩니다. 막히면 [TROUBLESHOOTING.md](TROUBLESHOOTING.md) 를 봅니다.

## 한 주의 흐름

매주 같은 순서입니다. 그림 한 장으로 외워 두세요.

```text
  ┌─────────────────────────────────────────────────────────────────────┐
  │ 1. 시작     python tools/start_week.py N                              │
  │             → my-work/ 에 N주차 시작 상태 (앞 주 완성본 + 새로 받는 파일 │
  │               − 내가 직접 만드는 파일)                                   │
  │                              │                                        │
  │ 2. 따라 하기  weekNN-…/README.md 를 위에서 아래로, 명령은 my-work/ 에서   │
  │              (인쇄용 요약: weekNN-…/따라하기_한장.md)                    │
  │                              │                                        │
  │ 3. 확인     python tools/check_week.py N --dir my-work                 │
  │                              │                                        │
  │             RESULT: ALL OK ──┼── 통과 → 다음 주로                      │
  │                              │                                        │
  │             FAIL / 막힘 ─────┘                                        │
  │ 4. 막히면   ① 오류 창을 통째로 Claude 에게 (TROUBLESHOOTING.md 의 틀)   │
  │             ② 완성본 weekNN-…/ 과 내 파일을 비교                       │
  │             ③ 그래도 안 되면 완성본 폴더로 갈아타서 계속                 │
  │                (다음 주는 python tools/start_week.py N+1 로 다시 시작)  │
  └─────────────────────────────────────────────────────────────────────┘
```

- **my-work/** 는 내 작업 폴더이고 GitHub 에 올라가지 않습니다.
- **weekNN-…/ (완성본)** 은 그 주가 끝났을 때의 모습입니다. 어느 주에서 시작해도 그 폴더만으로 돌아갑니다. 다만 거기서 파일을 고치면 완성본이 바뀌니, 연습은 `my-work/` 에서 하는 것을 권합니다.
- 주차 README 의 `## 시작 전 확인` 에 "새로 받는 파일"과 "내가 직접 만드는 파일"이 나눠 적혀 있습니다.

## 주차 한눈에

| 주 | 걸리는 시간(대략) | 시작 명령 |
|---|---|---|
| 0 환경 준비 | 30~60분 | `python tools/start_week.py 0` |
| 1 Python | 1~1.5시간 | `python tools/start_week.py 1` |
| 2 데이터 | 1~1.5시간 | `python tools/start_week.py 2` |
| 3 규칙 | 1~1.5시간 | `python tools/start_week.py 3` |
| 4 과거 시험 | 1~1.5시간 | `python tools/start_week.py 4` |
| 5 모의 자동매매 | 1.5~2시간 | `python tools/start_week.py 5` |
| 6 안전장치 | 1.5~2시간 | `python tools/start_week.py 6` |
| 7 운영 화면 | 1~1.5시간 | `python tools/start_week.py 7` |
| 8 AI 예측 | 1시간 | `python tools/start_week.py 8` |
| 9 확장 | 1.5~2시간 | `python tools/start_week.py 9` |

시간은 어디까지나 대략입니다(실행 시간이 아니라 읽고 따라 치는 시간).
