"""
사용: python doctor.py kiwoom
6개 항목을 점검해 OK / FAIL 한 줄씩 출력. 키 값은 절대 출력하지 않음.
"""
import os
import sys
import time

from dotenv import load_dotenv

load_dotenv()

EXPECTED_COLS = ["symbol", "date", "open", "high", "low", "close", "volume"]


def line(n, name, ok, detail=""):
    print(f"[{n}] {name:<10} {'OK  ' if ok else 'FAIL'} {detail}")
    return ok


def doctor_kiwoom() -> bool:
    import requests
    import kiwoom_client as kc

    results = []

    # 1. ENV
    k, s = os.getenv("KIWOOM_APP_KEY"), os.getenv("KIWOOM_APP_SECRET")
    results.append(line(1, "ENV", bool(k and s),
                        f"KIWOOM_APP_KEY({len(k or '')}자) KIWOOM_APP_SECRET({len(s or '')}자) / 도메인 {kc.BASE_URL}"))
    if not results[-1]:
        return False

    # 2. TOKEN (au10001)
    try:
        cli = kc.KiwoomClient()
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
    if target == "kiwoom":
        ok = doctor_kiwoom()
    elif target == "kis":
        print("kis_client.py 점검은 아직 없습니다."); ok = False
    else:
        print("사용법: python doctor.py kiwoom"); ok = False
    print("RESULT:", "ALL OK" if ok else "FAIL")
    sys.exit(0 if ok else 1)
