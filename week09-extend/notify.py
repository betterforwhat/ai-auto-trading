"""
notify: 알림과 승인. 텔레그램 봇으로 보내고, 설정이 없으면 터미널에 보여 준다.

  send(text)        알림 한 건 보내기
  ask(text)         "이 주문 낼까요?" 묻고 승인/거절 받기 → True / False (시간 안에 답이 없으면 거절)

.env
  TELEGRAM_BOT_TOKEN=   @BotFather 에게 받은 토큰 (키와 똑같이 .env 에만 둔다)
  TELEGRAM_CHAT_ID=     내 대화방 번호 (python notify.py --whoami 로 확인)
  APPROVE_TIMEOUT=120   승인 기다리는 시간(초)

실행  python notify.py "보낼 말"     알림 시험
      python notify.py --whoami      봇에게 아무 말이나 보낸 뒤 실행하면 내 chat id 를 알려 준다
"""
from __future__ import annotations

import os
import sys
import time

import requests
from dotenv import load_dotenv

load_dotenv()

API = "https://api.telegram.org/bot{token}/{method}"
TIMEOUT = 10


def _conf() -> tuple[str | None, str | None]:
    return os.getenv("TELEGRAM_BOT_TOKEN") or None, os.getenv("TELEGRAM_CHAT_ID") or None


def _call(method: str, **params) -> dict:
    token, _ = _conf()
    r = requests.post(API.format(token=token, method=method), json=params, timeout=TIMEOUT + params.get("timeout", 0))
    d = r.json()
    if not d.get("ok"):
        raise RuntimeError(f"텔레그램 {method} 실패: {d.get('description')}")
    return d


def enabled() -> bool:
    return all(_conf())


def send(text: str) -> bool:
    """보냈으면 True. 텔레그램 설정이 없거나 실패하면 터미널에 찍고 False (알림 실패로 주문 흐름을 죽이지 않는다)."""
    token, chat = _conf()
    if not (token and chat):
        print(f"[알림·터미널] {text}")
        return False
    try:
        _call("sendMessage", chat_id=chat, text=text)
        return True
    except Exception as e:                                # 알림은 부가 기능. 실패해도 기록만 하고 진행
        print(f"[알림 실패 → 터미널] {type(e).__name__}: {e}\n{text}")
        return False


def ask(text: str, timeout: int | None = None) -> bool:
    """승인 받기. 텔레그램이면 [승인][거절] 버튼, 아니면 터미널에서 y/n. 답이 없으면 거절."""
    token, chat = _conf()
    timeout = int(os.getenv("APPROVE_TIMEOUT") or 120) if timeout is None else timeout
    if not (token and chat):
        if not sys.stdin.isatty():
            print(f"[승인 요청] {text}\n  → 물어볼 사람이 없어 거절로 처리 (자동 실행에서는 --yes 를 명시해야 주문합니다)")
            return False
        return input(f"[승인 요청] {text}\n  주문할까요? (y/n) ").strip().lower() in ("y", "yes", "ㅛ")
    tag = str(int(time.time()))
    keyboard = {"inline_keyboard": [[{"text": "승인", "callback_data": f"ok:{tag}"},
                                     {"text": "거절", "callback_data": f"no:{tag}"}]]}
    try:
        _call("sendMessage", chat_id=chat, text=text, reply_markup=keyboard)
        last = _call("getUpdates", timeout=0).get("result", [])
        offset = (last[-1]["update_id"] + 1) if last else None
        deadline = time.time() + timeout
        while time.time() < deadline:
            wait = max(1, min(25, int(deadline - time.time())))
            ups = _call("getUpdates", timeout=wait, **({"offset": offset} if offset else {})).get("result", [])
            for u in ups:
                offset = u["update_id"] + 1
                cq = u.get("callback_query")
                if cq and str(cq.get("message", {}).get("chat", {}).get("id")) == str(chat) and cq.get("data", "").endswith(tag):
                    ok = cq["data"].startswith("ok:")
                    _call("answerCallbackQuery", callback_query_id=cq["id"], text="승인했습니다" if ok else "거절했습니다")
                    return ok
        send("승인 시간이 지나 주문하지 않았습니다.")
        return False
    except Exception as e:
        print(f"[승인 요청 실패 → 거절] {type(e).__name__}: {e}")
        return False


if __name__ == "__main__":
    if "--whoami" in sys.argv:
        if not _conf()[0]:
            sys.exit("TELEGRAM_BOT_TOKEN 이 .env 에 없습니다.")
        ups = _call("getUpdates", timeout=0).get("result", [])
        chats = {u["message"]["chat"]["id"]: u["message"]["chat"].get("first_name", "") for u in ups if "message" in u}
        if not chats:
            sys.exit("봇에게 먼저 아무 말이나 보낸 뒤 다시 실행하세요.")
        for cid, who in chats.items():
            print(f"TELEGRAM_CHAT_ID={cid}   ({who})")
    else:
        msg = " ".join(a for a in sys.argv[1:] if not a.startswith("--")) or "투자 시스템 알림 시험입니다."
        print("보냄" if send(msg) else "텔레그램 설정이 없어 터미널에만 표시했습니다.")
