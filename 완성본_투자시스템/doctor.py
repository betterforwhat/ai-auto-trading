"""
doctor: 내 설정이 어디까지 준비됐는지 본다. 키 값은 절대 출력하지 않는다 (있는지와 글자 수만 본다).

  python doctor.py               설정 점검. 네트워크로 나가지 않는다.
                                 가상 · 모의 · 실전 창구마다 준비됐는지, 지금 고른 창구, 실전 스위치, 비상 정지, 일봉의 마지막 날
  python doctor.py kiwoom        키움 모의투자 서버에 실제로 물어본다: 토큰 → 일봉 → 모양 → 값 → 이어받기 (여섯 줄)
  python doctor.py kiwoom_live   같은 여섯 줄을 키움 실전 서버에 묻는다 (일봉 조회만. 주문 · 계좌는 건드리지 않는다)

창구의 현금 · 보유까지 보려면  python broker.py 창구이름  (조회만)
"""
import datetime as dt
import os
import sqlite3
import sys
import time

import settings          # 이 폴더의 .env 를 읽는다 (settings.ENV_FILE)

EXPECTED_COLS = ["symbol", "date", "open", "high", "low", "close", "volume"]


def line(n, name, ok, detail=""):
    print(f"[{n}] {name:<10} {'OK  ' if ok else 'FAIL'} {detail}")
    return ok


def _pad(s: str, width: int) -> str:
    return s + " " * max(0, width - sum(2 if ord(ch) > 0x2E80 else 1 for ch in s))     # 한글은 두 칸


# ── 설정 점검 (네트워크 없음) ────────────────────────────────────
def setup() -> bool:
    """창구 표(broker.SPECS)의 창구마다 .env 에 필요한 줄이 있는지 본다. 고른 창구가 준비됐으면 True."""
    import broker as B
    import brokers

    chosen = settings.ORDER_BROKER
    print("═══ 설정 점검 · 네트워크로 나가지 않습니다 · 키 값은 보여 주지 않습니다")
    print(f"  .env        {'있음' if settings.ENV_FILE.exists() else '없음 → .env.example 을 복사해 .env 를 만듭니다 (없어도 가상으로는 전부 됩니다)'}")
    if chosen not in B.SPECS:
        print(f"  고른 창구   ORDER_BROKER={chosen} → 이런 창구는 없습니다 ({' | '.join(B.NAMES)})")
        print("RESULT: FAIL")
        return False
    print(f"  고른 창구   ORDER_BROKER={chosen} → {B.label(chosen)} · {B.SPECS[chosen].kind}")
    if settings.BROKERS:
        print(f"  화면에서 고를 창구   BROKERS={','.join(settings.BROKERS)}")

    print(f"\n  {_pad('종류', 6)}{_pad('창구', 24)}{_pad('.env 에 적는 이름', 20)}{_pad('준비', 10)}비어 있는 줄")
    lacking = {}
    for name, spec in B.SPECS.items():
        lacking[name] = B.missing(name)
        state = "OK" if not lacking[name] else "키 없음"
        mark = "  ← 지금 고른 창구" if name == chosen else ""
        tail = " · ".join(lacking[name]) or (spec.note or "")
        print(f"  {_pad(spec.kind, 6)}{_pad(B.label(name), 24)}{_pad(name, 20)}{_pad(state, 10)}{tail}{mark}")

    sw = []
    sw.append("LIVE_TRADING=yes" if settings.LIVE_TRADING else "LIVE_TRADING 없음")
    sw.append(f"한 건 한도 {settings.LIVE_MAX_ORDER_KRW:,}원" if settings.LIVE_MAX_ORDER_KRW else "한 건 한도 비어 있음")
    sw.append(f"하루 손실 한도 {settings.LIVE_MAX_DAILY_LOSS_KRW:,}원" if settings.LIVE_MAX_DAILY_LOSS_KRW else "하루 손실 한도 비어 있음")
    print(f"\n  실전 스위치  {'켬' if settings.LIVE_READY else '꺼짐'} · {' · '.join(sw)}")
    print(f"  비상 정지    {'STOP 파일 있음 → 어떤 주문도 나가지 않습니다' if settings.STOP_FILE.exists() else 'STOP 파일 없음'}")
    try:
        con = sqlite3.connect(f"file:{settings.PRICES_DB}?mode=ro", uri=True)
        last = con.execute("SELECT MAX(date) FROM prices").fetchone()[0]
        con.close()
        age = (dt.date.today() - dt.date.fromisoformat(last)).days
        stale = age > settings.MAX_DATA_AGE_DAYS
        print(f"  일봉         마지막 {last} ({age}일 전)"
              + (f" → {settings.MAX_DATA_AGE_DAYS}일보다 오래돼 오늘 날짜의 주문은 검문소 [3] 에서 막힙니다. python collect2.py 로 새로 받습니다" if stale else ""))
    except Exception:
        print("  일봉         prices.sqlite 를 읽지 못했습니다 → python collect2.py")

    todo = []
    wanted = list(dict.fromkeys([chosen, *[n for n in brokers.names() if n in B.SPECS]]))
    for name in wanted:
        if lacking[name]:
            todo.append(f"{B.label(name)}({name}) 을(를) 쓰려면 .env 에 {' · '.join(lacking[name])} 을(를) 채웁니다.")
    if any(n in B.LIVE for n in wanted) and not settings.LIVE_READY:
        todo.append("실전 창구를 골랐지만 실전 스위치가 꺼져 있습니다. 조회는 되고, 주문은 검문소 [2] 에서 막힙니다. "
                    "켜려면 실전전환_점검표.md 를 먼저 채웁니다.")
    if B.SPECS[chosen].kind == "가상" and not todo:
        todo.append("지금은 가상(연습 계좌)입니다. 모의로 바꾸려면 .env 에 모의투자 키를 넣고 ORDER_BROKER=kiwoom 또는 kis 로 고칩니다.")
    if B.missing("kiwoom") and B.missing("kiwoom_live"):
        todo.append("키움 키가 없어 일봉을 새로 받지 못합니다. 받아 둔 일봉으로 연습할 때는 run_daily.py 에 --no-collect 를 붙입니다.")
    print("\n  다음에 할 일")
    for t in todo or ["없음. 고른 창구가 준비됐습니다. 연결까지 보려면 python broker.py 를 돌립니다 (조회만)."]:
        print(f"  - {t}")
    ok = not any(lacking[n] for n in wanted)
    print("RESULT:", "ALL OK" if ok else "FAIL")
    return ok


# ── 키움 서버 점검 (네트워크) ─────────────────────────────────────
def doctor_kiwoom(live: bool = False) -> bool:
    import kiwoom_client as kc

    results = []
    key_name, secret_name = kc.KEYS[bool(live)]

    # 1. ENV
    k, s = os.getenv(key_name), os.getenv(secret_name)
    results.append(line(1, "ENV", bool(k and s),
                        f"{key_name}({len(k or '')}자) {secret_name}({len(s or '')}자) / 도메인 {kc.LIVE_URL if live else kc.MOCK_URL}"))
    if not results[-1]:
        return False

    # 2. TOKEN (au10001)
    try:
        cli = kc.KiwoomClient(live=live)
        cli.get_token()
        results.append(line(2, "TOKEN", True, f"au10001 발급, 만료 {cli.token_expires}"))
    except Exception as e:
        results.append(line(2, "TOKEN", False, str(e)))
        return False

    # 3. API (ka10081, 1페이지)
    try:
        df = cli.get_daily("005930", max_pages=1)
        results.append(line(3, "API", len(df) > 0, f"ka10081 005930 {len(df)}행 ({df['date'].iloc[0]} ~ {df['date'].iloc[-1]})"))
    except Exception as e:
        results.append(line(3, "API", False, str(e)))
        return False

    # 4. SCHEMA
    cols = list(df.columns)
    results.append(line(4, "SCHEMA", cols == EXPECTED_COLS, f"columns={cols}"))

    # 5. VALUES (부호 제거·숫자·고저 정합)
    try:
        num_ok = all(str(df[c].dtype).startswith("int") for c in ["open", "high", "low", "close", "volume"])
        pos_ok = bool((df[["open", "high", "low", "close"]] > 0).all().all()) and bool((df["volume"] >= 0).all())
        hl_ok = bool(((df["low"] <= df[["open", "close"]].min(axis=1)) & (df[["open", "close"]].max(axis=1) <= df["high"])).all())
        last = df.iloc[-1]
        results.append(line(5, "VALUES", num_ok and pos_ok and hl_ok,
                            f"int형={num_ok} 양수={pos_ok} low≤open/close≤high={hl_ok} / 마지막 {last['date']} close={last['close']:,}"))
    except Exception as e:
        results.append(line(5, "VALUES", False, str(e)))

    # 6. PAGING + 429 : 2페이지 연속조회(1초 간격) + 429 1회 주입 후 재시도 확인
    try:
        real_post = cli._session.post
        state = {"calls": [], "injected": False}

        class _Fake429:
            status_code = 429
            headers = {"Retry-After": "1"}
            def json(self): return {}

        def patched(url, **kw):
            state["calls"].append(time.monotonic())
            if kw.get("headers", {}).get("cont-yn") == "Y" and not state["injected"]:
                state["injected"] = True
                return _Fake429()          # 2페이지 첫 시도에 429 주입
            return real_post(url, **kw)

        cli._session.post = patched
        t0 = time.monotonic()
        df2 = cli.get_daily("005930", max_pages=2)
        cli._session.post = real_post

        n_calls = len(state["calls"])
        gaps = [b - a for a, b in zip(state["calls"], state["calls"][1:])]
        gap_ok = all(g >= 0.95 for g in gaps)
        more_rows = len(df2) > len(df)
        no_dup = df2["date"].is_unique
        ok = state["injected"] and n_calls >= 3 and gap_ok and more_rows and no_dup
        results.append(line(6, "PAGING", ok,
                            f"호출 {n_calls}회(429 주입 1회 포함) 최소간격 {min(gaps):.2f}s / 1p {len(df)}행 → 2p {len(df2)}행 중복없음={no_dup} / {time.monotonic()-t0:.1f}s"))
    except Exception as e:
        results.append(line(6, "PAGING", False, str(e)))

    return all(results)


if __name__ == "__main__":
    target = (sys.argv[1] if len(sys.argv) > 1 else "").lower()
    if not target:
        sys.exit(0 if setup() else 1)
    if target in ("kiwoom", "kiwoom_live"):
        ok = doctor_kiwoom(live=target == "kiwoom_live")
    else:
        print(f"사용법: python doctor.py (설정 점검) · python doctor.py kiwoom · python doctor.py kiwoom_live\n"
              f"다른 창구의 연결은 python broker.py {target} 로 확인합니다 (현금 · 보유 조회만).")
        ok = False
    print("RESULT:", "ALL OK" if ok else "FAIL")
    sys.exit(0 if ok else 1)
