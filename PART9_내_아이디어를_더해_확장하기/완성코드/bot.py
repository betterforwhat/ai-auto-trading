"""
bot: 휴대전화 텔레그램에서 내 프로그램을 멈추고 상태를 묻는다. 주문을 내는 말은 없다.

  상태   오늘의 점검표(daily_check.py)를 보낸다
  정지   STOP 파일을 만든다 → 그때부터 화면 · 하루 루틴 · order.py 의 어떤 주문도 나가지 않는다
  재개   STOP 파일을 지운다
  그 밖  쓸 수 있는 말 세 가지를 알려 준다

내 대화방(.env 의 TELEGRAM_CHAT_ID)에서 온 말에만 답한다. 다른 대화방에서 온 말은 터미널에 한 줄 남기고 무시한다.
텔레그램과 말을 주고받는 방법은 notify.py 의 것을 그대로 쓴다. 봇을 켜기 전에 와 있던 말은 읽지 않는다.

실행  python bot.py        켜 두면 계속 듣는다. Ctrl+C 로 끈다.
"""
from __future__ import annotations

import datetime as dt
import sys
import time

import daily_check
import notify
import settings

HELP = "쓸 수 있는 말은 세 가지입니다.\n상태 · 오늘의 점검표를 보냅니다\n정지 · STOP 파일을 만들어 모든 주문을 멈춥니다\n재개 · STOP 파일을 지웁니다"


def answer(text: str) -> str:
    """받은 말 하나에 대한 답. 주문은 내지 않는다."""
    word = text.strip()
    if word == "상태":
        now = dt.datetime.now()
        return daily_check.build(now.date().isoformat(), now, practice=False)
    if word == "정지":
        if settings.STOP_FILE.exists():
            return "이미 정지돼 있습니다. 다시 시작하려면 '재개'를 보내세요."
        settings.STOP_FILE.touch()
        return "정지했습니다. STOP 파일을 만들었습니다. 지금부터 어떤 주문도 나가지 않습니다.\n다시 시작하려면 '재개'를 보내세요."
    if word == "재개":
        if not settings.STOP_FILE.exists():
            return "정지돼 있지 않습니다. 지금도 주문할 수 있는 상태입니다."
        settings.STOP_FILE.unlink()
        return "재개했습니다. STOP 파일을 지웠습니다. 다음 하루 루틴부터 다시 주문할 수 있습니다."
    return HELP


def main() -> int:
    token, chat = notify._conf()
    if not (token and chat):
        print("TELEGRAM_BOT_TOKEN 과 TELEGRAM_CHAT_ID 가 .env 에 있어야 합니다. (PART 5 걸음 4)")
        return 1
    last = notify._call("getUpdates", timeout=0).get("result", [])
    offset = last[-1]["update_id"] + 1 if last else None          # 켜기 전에 와 있던 말은 건너뛴다
    print(f"═══ bot · 내 대화방에서 '상태' · '정지' · '재개' 를 기다립니다. 끄려면 Ctrl+C")
    try:
        while True:
            try:
                ups = notify._call("getUpdates", timeout=25, **({"offset": offset} if offset else {})).get("result", [])
            except Exception as e:                                # 인터넷이 잠깐 끊겨도 봇은 죽지 않고 다시 듣는다
                print(f"  [연결 실패 → 5초 뒤 다시] {type(e).__name__}: {e}")
                time.sleep(5)
                continue
            for u in ups:
                offset = u["update_id"] + 1
                msg = u.get("message") or {}
                text = msg.get("text") or ""
                if not text:
                    continue
                if str(msg.get("chat", {}).get("id")) != str(chat):
                    print(f"  {dt.datetime.now():%H:%M:%S}  다른 대화방에서 온 말 → 무시")
                    continue
                reply = answer(text)
                notify._call("sendMessage", chat_id=chat, text=reply)
                print(f"  {dt.datetime.now():%H:%M:%S}  받음 '{text.strip()[:20]}' → 답 {reply.splitlines()[0]}")
    except KeyboardInterrupt:
        print("\n봇을 껐습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
