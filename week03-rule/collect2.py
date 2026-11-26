"""
collect2: watchlist.csv 종목의 일봉을 받아 ① 점검 → ② prices.csv → ③ prices.sqlite → ④ manifest.json

실행:  python collect2.py
설정(.env 또는 환경변수):
  BROKER=kiwoom|kis     사용할 클라이언트 (기본 kiwoom)
  START=YYYYMMDD        시작일 (기본: END 3년 전)
  END=YYYYMMDD          종료일 (기본: 오늘)
"""
import datetime as dt
import hashlib
import json
import os
import sqlite3
import sys

import pandas as pd
from dotenv import load_dotenv

load_dotenv()

BROKER = os.getenv("BROKER", "kiwoom").lower()
END = os.getenv("END") or dt.date.today().strftime("%Y%m%d")
START = os.getenv("START") or (dt.datetime.strptime(END, "%Y%m%d") - dt.timedelta(days=365 * 3)).strftime("%Y%m%d")
COLS = ["symbol", "date", "open", "high", "low", "close", "volume"]

if BROKER == "kiwoom":
    from kiwoom_client import KiwoomClient as Client, BASE_URL
    SOURCE = f"kiwoom ka10081 {BASE_URL}"
elif BROKER == "kis":
    from kis_client import KisClient as Client          # kis_client.py 필요
    SOURCE = "kis"
else:
    sys.exit(f"BROKER 값이 잘못됨: {BROKER!r} (kis | kiwoom)")

client = Client()


def fetch(code: str) -> pd.DataFrame:
    """START~END 일봉. cont-yn=Y 인 동안 next-key 로 이어받고(1초 간격) START 에 닿으면 중단."""
    df = client.get_daily(code, base_dt=END, max_pages=0, start=START)
    return df[COLS]


def check(df: pd.DataFrame, name: str) -> dict:
    """② 점검: 행 수·기간·중복·결측·OHLC 정합. 결과는 manifest 에 그대로 기록."""
    n = len(df)
    dup = int(df["date"].duplicated().sum())
    nulls = int(df[COLS].isna().sum().sum())
    ohlc_ok = bool(((df["low"] <= df[["open", "close"]].min(axis=1)) &
                    (df[["open", "close"]].max(axis=1) <= df["high"])).all()) if n else False
    positive = bool((df[["open", "high", "low", "close"]] > 0).all().all()) if n else False
    first, last = (df["date"].iloc[0], df["date"].iloc[-1]) if n else (None, None)
    expected = int((dt.datetime.strptime(END, "%Y%m%d") - dt.datetime.strptime(START, "%Y%m%d")).days * 250 / 365)
    status = "OK" if (n and dup == 0 and nulls == 0 and ohlc_ok and positive and n >= expected * 0.9) else "FAIL"
    print(f"  {name:<10} {code_width(df)} {n:>5}행  {first} ~ {last}  중복 {dup}  결측 {nulls}  "
          f"OHLC {'OK' if ohlc_ok else 'FAIL'}  → {status}")
    return {"rows": n, "first": first, "last": last, "dup": dup, "nulls": nulls,
            "ohlc_ok": ohlc_ok, "positive": positive, "expected_min": int(expected * 0.9), "status": status}


def code_width(df: pd.DataFrame) -> str:
    return f"({df['symbol'].iloc[0]})" if len(df) else "(-)"


def main():
    print(f"═══ collect2 · {SOURCE} · {START} ~ {END}")
    WATCH = pd.read_csv("watchlist.csv", dtype=str)                       # code, name
    frames, report = [], {}
    for code, name in zip(WATCH["code"], WATCH["name"]):
        df = fetch(code).drop_duplicates("date").sort_values("date")       # ① 받기
        report[code] = {"name": name, **check(df, name)}                   # ② 점검
        frames.append(df)

    prices = pd.concat(frames)[COLS]
    prices.to_csv("prices.csv", index=False)                               # ③ CSV

    con = sqlite3.connect("prices.sqlite")                                 # ④ SQLite
    con.execute("CREATE TABLE IF NOT EXISTS prices (symbol TEXT, date TEXT, open REAL, "
                "high REAL, low REAL, close REAL, volume INTEGER, PRIMARY KEY(symbol, date))")
    con.executemany("INSERT OR REPLACE INTO prices VALUES (?,?,?,?,?,?,?)",
                    prices.itertuples(index=False, name=None))
    con.commit()
    n_db = con.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
    con.close()

    manifest = {                                                           # ⑤ manifest
        "source": SOURCE,
        "requested": [START, END],
        "collected_at": dt.datetime.now().isoformat(timespec="seconds"),
        "symbols": report,
        "csv_rows": int(len(prices)),
        "sqlite_rows": int(n_db),
        "csv_sha256": hashlib.sha256(open("prices.csv", "rb").read()).hexdigest()[:16],
    }
    json.dump(manifest, open("manifest.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    fails = [c for c, r in report.items() if r["status"] != "OK"]
    print(f"\nprices.csv {len(prices):,}행 · prices.sqlite {n_db:,}행 · manifest.json (sha {manifest['csv_sha256']})")
    print("RESULT:", "ALL OK" if not fails else f"FAIL {fails}")
    sys.exit(0 if not fails else 1)


if __name__ == "__main__":
    main()
