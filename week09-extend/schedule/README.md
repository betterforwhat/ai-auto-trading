# 예약 실행 — 평일 09:05 에 하루 루틴 돌리기

먼저 손으로 여러 날 돌려 본 뒤에 예약한다. 예약은 "내가 없어도 돈다"는 뜻이므로, 검문소(`python guard.py --drill`)가 전부 OK 인지 확인하고 시작한다.
컴퓨터가 꺼져 있던 날은 돌지 않는다. 잠자기였다면 깨어날 때 한 번 돈다(Mac 설명서 launchd.plist 기준. 15:20 이 지난 뒤라면 주문은 검문소의 주문 시간에서 막힌다). 멈추고 싶으면 폴더에 `STOP` 이라는 빈 파일을 만든다.

예약은 가상 증권사(`ORDER_BROKER=paper`)로만 한다. `--yes` 는 사람의 승인을 건너뛰는 옵션이라, 가상 증권사에서 충분히 지켜본 뒤에만 쓴다.

## 먼저: `__PROJECT_DIR__` 를 내 폴더 경로로 바꾸기

`com.myinvestment.daily.plist` 안에는 `__PROJECT_DIR__` 라는 자리 표시가 다섯 곳 있다. 내 컴퓨터의 이 폴더(`week07-dashboard`) 전체 경로로 바꿔야 동작한다. 경로는 폴더 안에서 `pwd` 로 확인한다. 이 폴더에는 `.venv` 가 있어야 한다. 가상환경이 이 폴더 밖(저장소 루트 등)에 있다면 plist 의 python 줄(`…/.venv/bin/python`)만 그 경로로 따로 고친다.

## Mac

1. 내 경로가 들어간 plist 를 `LaunchAgents` 에 만든다. 폴더 안에서 한 줄:

```bash
sed "s|__PROJECT_DIR__|$(pwd)|g" schedule/com.myinvestment.daily.plist > ~/Library/LaunchAgents/com.myinvestment.daily.plist
```

   만든 파일에 `__PROJECT_DIR__` 가 남아 있지 않은지 확인한다. 아무것도 찍히지 않아야 한다. 경로에 공백이 있으면 이 방법은 안전하지 않으니 파일을 직접 열어 고친다.

```bash
grep __PROJECT_DIR__ ~/Library/LaunchAgents/com.myinvestment.daily.plist
```

2. 등록

```bash
launchctl load ~/Library/LaunchAgents/com.myinvestment.daily.plist
```

3. 지금 한 번 시험

```bash
launchctl start com.myinvestment.daily && sleep 20 && tail -20 out/run_daily.log
```

4. 해제

```bash
launchctl unload ~/Library/LaunchAgents/com.myinvestment.daily.plist && rm ~/Library/LaunchAgents/com.myinvestment.daily.plist
```

## Windows (작업 스케줄러)

PowerShell 에서 명령 한 줄로 등록한다. `<내 폴더>` 를 이 폴더의 전체 경로로 바꿔서 친다(폴더 안에서 `(Get-Location).Path` 로 확인). `out` 폴더가 있어야 로그가 저장되니, 먼저 손으로 `python run_daily.py` 를 한 번 돌려 둔다.

등록

```powershell
schtasks /Create /TN "my-investment-daily" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 09:05 /TR "cmd /c cd /d <내 폴더> && .venv\Scripts\python.exe run_daily.py --yes >> out\run_daily.log 2>&1"
```

지금 한 번 시험

```powershell
schtasks /Run /TN "my-investment-daily"
```

해제

```powershell
schtasks /Delete /TN "my-investment-daily" /F
```

화면으로 하고 싶다면 "작업 스케줄러 → 기본 작업 만들기"에서 같은 내용을 넣는다. 매주 월~금 09:05, 프로그램은 `<내 폴더>\.venv\Scripts\python.exe`, 인수는 `run_daily.py --yes`, 시작 위치는 `<내 폴더>`.

## 예약한 뒤 볼 것

| 볼 곳 | 무엇을 |
|---|---|
| `out/run_daily.log` | [1]~[7] 이 전부 OK 인가, 어디서 멈췄나 |
| 텔레그램 | 신호·주문·멈춤 알림이 왔나 (연결했다면) |
| `streamlit run app.py` → 오늘 탭 | 마지막 하루 루틴 시각과 상태 |

`--yes` 는 승인을 건너뛴다. 승인을 직접 누르고 싶으면 `--yes` 를 빼고 텔레그램을 연결한다(`APPROVE_TIMEOUT` 초 안에 답이 없으면 주문하지 않는다).
