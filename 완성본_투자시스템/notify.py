"""
notify: 알림과 승인. 텔레그램 봇으로 보내고, 설정이 없으면 터미널에 보여 준다.

  send(text, kind)  알림 한 건 보내기. kind 는 알림의 종류 (알림 설정 alerts.json 에서 켜고 끈다)
  ask(text)         "이 주문 낼까요?" 묻고 승인/거절 받기 → True / False (시간 안에 답이 없으면 거절)

.env
  TELEGRAM_BOT_TOKEN=   @BotFather 에게 받은 토큰 (키와 똑같이 .env 에만 둔다)
  TELEGRAM_CHAT_ID=     내 대화방 번호 (python notify.py --whoami 로 확인)
  APPROVE_TIMEOUT=120   승인 기다리는 시간(초)

알림 설정 (alerts.json, 화면의 '알림 설정' 칸이 만든다. 파일이 없으면 예전과 똑같이 모두 보낸다)
  signal  새 신호 (run_daily 4 걸음)            order  주문 접수와 체결 (화면 [주문 보내기] · run_daily 하루 결과)
  daily   매일 점검표 (daily_check)             daily_quiet  주문이 없는 날에도 점검표를 보낼지
  passed  통과한 종목 요약 (점검표 다음에 한 건. 파일이 있을 때만)
  멈춤 · 오류(kind="stop"), 시험 알림(kind="test"), 종류 없는 알림은 끌 수 없다. 항상 보낸다.
  봇 토큰은 이 파일에 적지 않는다. .env 에만 둔다.

실행  python notify.py "보낼 말"     알림 시험
      python notify.py --whoami      봇에게 아무 말이나 보낸 뒤 실행하면 내 chat id 를 알려 준다
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")     # 이 폴더의 .env 만 읽는다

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


ALERTS_FILE = Path(__file__).resolve().parent / "alerts.json"
KINDS = {"signal": "새 신호", "order": "주문 접수와 체결", "daily": "매일 점검표", "daily_quiet": "주문이 없는 날에도 점검표",
         "passed": "통과한 종목 요약"}
ALWAYS = {"stop": "멈춤과 오류", "test": "시험 알림"}        # 끌 수 없는 알림
DEFAULT = {"signal": True, "order": True, "daily": True, "daily_quiet": True, "passed": False}   # 파일이 없을 때 = 예전과 같다


def alert_settings() -> dict:
    """alerts.json 을 읽는다. 없으면 DEFAULT (예전처럼 다 보내고, 예전에 없던 통과한 종목 요약만 보내지 않는다)."""
    if not ALERTS_FILE.exists():
        return dict(DEFAULT)
    saved = json.loads(ALERTS_FILE.read_text(encoding="utf-8"))
    return {k: bool(saved.get(k, v)) for k, v in DEFAULT.items()}


def save_alert_settings(values: dict) -> None:
    ALERTS_FILE.write_text(json.dumps({k: bool(values.get(k, v)) for k, v in DEFAULT.items()}, ensure_ascii=False, indent=2),
                           encoding="utf-8")


def allowed(kind: str | None) -> bool:
    """이 종류의 알림을 보내도 되나. 종류가 없거나 끌 수 없는 종류면 늘 True."""
    if kind is None or kind in ALWAYS:
        return True
    conf = alert_settings()
    if kind == "daily_quiet":                            # 주문이 없는 날의 점검표: 점검표도 켜져 있고, 조용한 날도 보내기로 했을 때
        return conf["daily"] and conf["daily_quiet"]
    return conf.get(kind, True)


def send(text: str, kind: str | None = None) -> bool:
    """보냈으면 True. 텔레그램 설정이 없거나 실패하면 터미널에 찍고 False (알림 실패로 주문 흐름을 죽이지 않는다).
    kind 를 알림 설정에서 꺼 두었으면 보내지 않고 터미널에만 찍는다 (alerts.json 이 없으면 예전과 같다)."""
    if not allowed(kind):
        print(f"[알림 꺼 둠 · {KINDS.get(kind, kind)} → 터미널만] {text}")
        return False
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
