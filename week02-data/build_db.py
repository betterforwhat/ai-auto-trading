"""
build_db: 키움 키 없이도 PART 2 의 결과물을 똑같이 만든다.

prices.csv (교육용 예시 일봉) ─① 점검 → ② prices.sqlite → ③ manifest.json (csv_sha256 지문)

실행:  python build_db.py            prices.csv 로 prices.sqlite · manifest.json 을 (다시) 만든다
      python build_db.py --check    임시 폴더에만 만들어 본다 (내 파일은 건드리지 않음)
collect2.py 와 같은 점검·같은 manifest 모양이라서, 이후 주차는 어느 길로 만들었든 똑같이 읽는다.
"""
import datetime as dt
import hashlib
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
CSV = HERE / "prices.csv"
WATCH = HERE / "watchlist.csv"
COLS = ["symbol", "date", "open", "high", "low", "close", "volume"]
SOURCE = "교육용 예시 prices.csv (키움 모의투자 일봉을 정리한 파일)"


def check(df: pd.DataFrame, name: str, code: str, start: str, end: str) -> dict:
    """행 수·기간·중복·결측·OHLC 정합. collect2.py 의 check() 와 같은 기준."""
    n = len(df)
    dup = int(df["date"].duplicated().sum())
    nulls = int(df[COLS].isna().sum().sum())
    ohlc_ok = bool(((df["low"] <= df[["open", "close"]].min(axis=1)) &
                    (df[["open", "close"]].max(axis=1) <= df["high"])).all()) if n else False
    positive = bool((df[["open", "high", "low", "close"]] > 0).all().all()) if n else False
    first, last = (df["date"].iloc[0], df["date"].iloc[-1]) if n else (None, None)
    days = (dt.datetime.strptime(end, "%Y%m%d") - dt.datetime.strptime(start, "%Y%m%d")).days
    expected = int(days * 250 / 365)
    status = "OK" if (n and dup == 0 and nulls == 0 and ohlc_ok and positive and n >= expected * 0.9) else "FAIL"
    print(f"  {name:<10} ({code}) {n:>5}행  {first} ~ {last}  중복 {dup}  결측 {nulls}  "
          f"OHLC {'OK' if ohlc_ok else 'FAIL'}  → {status}")
    return {"rows": n, "first": first, "last": last, "dup": dup, "nulls": nulls,
            "ohlc_ok": ohlc_ok, "positive": positive, "expected_min": int(expected * 0.9), "status": status}


def main() -> int:
    out = Path(tempfile.mkdtemp()) if "--check" in sys.argv else HERE
    DB, MANIFEST = out / "prices.sqlite", out / "manifest.json"
    if not CSV.exists():
        print(f"{CSV.name} 가 없습니다. week02-data/prices.csv 를 확인하세요.")
        return 1
    prices = pd.read_csv(CSV, dtype={"symbol": str})[COLS]
    names = dict(pd.read_csv(WATCH, dtype=str).values)          # code -> name
    start = prices["date"].min().replace("-", "")
    end = prices["date"].max().replace("-", "")
    print(f"═══ build_db · {SOURCE} · {start} ~ {end}")

    report = {}
    for code, g in prices.groupby("symbol"):                      # ① 점검
        report[code] = {"name": names.get(code, code),
                        **check(g.sort_values("date"), names.get(code, code), code, start, end)}

    con = sqlite3.connect(DB)                                     # ② SQLite (다시 돌려도 같은 결과)
    con.execute("DROP TABLE IF EXISTS prices")
    con.execute("CREATE TABLE prices (symbol TEXT, date TEXT, open REAL, high REAL, low REAL, "
                "close REAL, volume INTEGER, PRIMARY KEY(symbol, date))")
    con.executemany("INSERT OR REPLACE INTO prices VALUES (?,?,?,?,?,?,?)",
                    prices.itertuples(index=False, name=None))
    con.commit()
    n_db = con.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
    con.close()

    manifest = {                                                  # ③ manifest (지문)
        "source": SOURCE,
        "requested": [start, end],
        "collected_at": dt.datetime.now().isoformat(timespec="seconds"),
        "symbols": report,
        "csv_rows": int(len(prices)),
        "sqlite_rows": int(n_db),
        "csv_sha256": hashlib.sha256(CSV.read_bytes()).hexdigest()[:16],
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    fails = [c for c, r in report.items() if r["status"] != "OK"]
    where = "임시 폴더(확인만)" if "--check" in sys.argv else "저장"
    print(f"\nprices.csv {len(prices):,}행 · prices.sqlite {n_db:,}행 · manifest.json (sha {manifest['csv_sha256']}) · {where}")
    print("RESULT:", "ALL OK" if not fails else f"FAIL {fails}")
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main())
