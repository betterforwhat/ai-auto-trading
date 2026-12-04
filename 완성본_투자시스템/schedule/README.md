# 예약 실행 — 평일 09:05 에 하루 루틴 돌리기

먼저 손으로 여러 날 돌려 본 뒤에 예약한다. 예약은 "내가 없어도 돈다"는 뜻이므로, 검문소(`python guard.py --drill`)가 전부 OK 인지 확인하고 시작한다.
컴퓨터가 꺼져 있던 날은 돌지 않는다. 잠자기였다면 깨어날 때 한 번 돈다(Mac 설명서 launchd.plist 기준. 15:20 이 지난 뒤라면 주문은 검문소의 주문 시간에서 막힌다). 멈추고 싶으면 폴더에 `STOP` 이라는 빈 파일을 만든다.

## Mac

1. `com.myinvestment.daily.plist` 를 열어 `/Users/이름/Desktop/my-investment` 다섯 곳을 내 폴더 경로로 바꾼다. (터미널에서 `pwd` 로 확인)
2. 등록

```bash
cp schedule/com.myinvestment.daily.plist ~/Library/LaunchAgents/ && launchctl load ~/Library/LaunchAgents/com.myinvestment.daily.plist
```

3. 지금 한 번 시험

```bash
launchctl start com.myinvestment.daily && sleep 20 && tail -20 out/run_daily.log
```

4. 해제

```bash
launchctl unload ~/Library/LaunchAgents/com.myinvestment.daily.plist && rm ~/Library/LaunchAgents/com.myinvestment.daily.plist
```

## Windows (PowerShell, 폴더 경로는 내 것으로)

등록

```powershell
schtasks /Create /TN "my-investment-daily" /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 09:05 /TR "cmd /c cd /d C:\Users\이름\Desktop\my-investment && .venv\Scripts\python.exe run_daily.py --yes >> out\run_daily.log 2>&1"
```

지금 한 번 시험

```powershell
schtasks /Run /TN "my-investment-daily"
```

해제

```powershell
schtasks /Delete /TN "my-investment-daily" /F
```

## 예약한 뒤 볼 것

| 볼 곳 | 무엇을 |
|---|---|
| `out/run_daily.log` | [1]~[7] 이 전부 OK 인가, 어디서 멈췄나 |
| 텔레그램 | 신호·주문·멈춤 알림이 왔나 |
| `streamlit run app.py` → 오늘 탭 | 마지막 하루 루틴 시각과 상태 |

`--yes` 는 승인을 건너뛴다. 승인을 직접 누르고 싶으면 `--yes` 를 빼고 텔레그램을 연결한다(`APPROVE_TIMEOUT` 초 안에 답이 없으면 주문하지 않는다).

## 실전 창구(`kiwoom_live` · `kis_live`)에서 예약할 때

실전 창구에서는 `--yes` 를 쓸 수 없다. `--yes` 가 붙어 있으면 하루 루틴이 [3 계획] 에서 멈추고 멈췄다고 알린다. 주문은 한 건도 나가지 않는다.

| 할 일 | 방법 |
|---|---|
| 명령에서 `--yes` 를 뺀다 | Mac 은 plist 의 `<string>--yes</string>` 한 줄을 지운다. Windows 는 등록 명령의 `run_daily.py --yes` 에서 `--yes` 를 지운다 |
| 텔레그램을 연결한다 | `.env` 의 `TELEGRAM_BOT_TOKEN` · `TELEGRAM_CHAT_ID` (`python notify.py --whoami`) |
| 주문마다 승인한다 | 텔레그램에 온 [승인] · [거절] 버튼을 누른다. `APPROVE_TIMEOUT` 초 안에 누르지 않으면 주문하지 않는다 |

텔레그램이 없으면 예약 실행에는 물어볼 사람이 없으므로 거절로 처리하고 주문하지 않는다.
예약은 실전전환_점검표.md 의 12번(첫 주문은 화면에서 한 건씩)을 끝낸 뒤에 한다.
