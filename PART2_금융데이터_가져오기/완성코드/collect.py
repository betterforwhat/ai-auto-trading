"""
watchlist.csv 종목의 일봉을 받아 data/ 에 CSV 로 저장.
증권사는 .env 의 BROKER=kis|kiwoom 한 줄로 선택.
"""
import csv
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BROKER = os.getenv("BROKER", "kiwoom").lower()

if BROKER == "kiwoom":
    from kiwoom_client import KiwoomClient as Client
elif BROKER == "kis":
    from kis_client import KisClient as Client          # noqa: F401  (kis_client.py 필요)
else:
    sys.exit(f"BROKER 값이 잘못됨: {BROKER!r} (kis | kiwoom)")


def main():
    out = Path("data"); out.mkdir(exist_ok=True)
    client = Client()
    with open("watchlist.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            code, name = row["code"].strip(), row.get("name", "").strip()
            df = client.get_daily(code, max_pages=1)
            path = out / f"{BROKER}_{code}.csv"
            df.to_csv(path, index=False)
            print(f"[{BROKER}] {code} {name}: {len(df)}행 ({df['date'].iloc[0]} ~ {df['date'].iloc[-1]}) -> {path}")


if __name__ == "__main__":
    main()
