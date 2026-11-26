"""
settings: 돈과 관련된 숫자는 전부 여기 한 곳에만 둔다.

백테스트(backtest.py)와 실제 주문(order.py)이 같은 숫자를 읽는다.
숫자를 바꾸고 싶으면 이 파일을 고치지 말고 .env 에 같은 이름으로 적는다. (예: SEED=5000000)
"""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent


def _f(name: str, default: float) -> float:
    return float(os.getenv(name) or default)


def _i(name: str, default: int) -> int:
    return int(float(os.getenv(name) or default))


# ── 돈 ───────────────────────────────────────────────────
SEED = _i("SEED", 10_000_000)             # 굴릴 돈(원). 종목 수로 똑같이 나눠 종목마다 한 칸씩 준다.

# ── 비용 (2026년 기준, 강의 전 증권사 공지로 다시 확인) ────────
FEE_RATE = _f("FEE_RATE", 0.00015)        # 매매 수수료 0.015% (살 때·팔 때 모두)
SELL_TAX_RATE = _f("SELL_TAX_RATE", 0.0020)   # 팔 때 세금 0.20% (코스피: 거래세 0.05% + 농특세 0.15% / 코스닥: 거래세 0.20%)
SLIPPAGE = _f("SLIPPAGE", 0.0005)         # 생각한 값보다 0.05% 불리하게 체결된다고 가정

# ── 검문소 한도 (guard.py) ─────────────────────────────────
MAX_ORDER_KRW = _i("MAX_ORDER_KRW", SEED)           # 주문 한 건 최대 금액 (기본: 굴릴 돈 전체. 이걸 넘는 주문은 실수다)
MAX_ORDERS_PER_DAY = _i("MAX_ORDERS_PER_DAY", 6)    # 하루 최대 주문 건수
MAX_DATA_AGE_DAYS = _i("MAX_DATA_AGE_DAYS", 10)     # 마지막 일봉이 이보다 오래됐으면 주문 금지 (긴 연휴가 9일쯤)
PRICE_BAND = _f("PRICE_BAND", 0.15)                 # 주문가가 전일 종가에서 ±15% 넘게 벗어나면 금지
MARKET_OPEN, MARKET_CLOSE = "09:00", "15:20"        # 이 시간에만 주문

# ── 주문 창구 ──────────────────────────────────────────────
# paper  = 내 컴퓨터 안의 가상 증권사 (돈·API 키 필요 없음, 연습용)
# kiwoom = 키움 모의투자 서버 (모의투자 키 필요)
ORDER_BROKER = (os.getenv("ORDER_BROKER") or "paper").lower()

# ── 파일 위치 ──────────────────────────────────────────────
PRICES_DB = ROOT / "prices.sqlite"        # collect2.py 가 만든 일봉 창고
WATCHLIST = ROOT / "watchlist.csv"
OUT = ROOT / "out"                        # 실행 결과(표·기록)
CHARTS = ROOT / "charts"                  # 그림
LEDGER_DB = OUT / "ledger.sqlite"         # 주문 장부
PAPER_ACCOUNT = OUT / "paper_account.json"   # 가상 증권사 계좌
STOP_FILE = ROOT / "STOP"                 # 이 파일이 있으면 모든 주문이 멈춘다 (비상 정지)

OUT.mkdir(exist_ok=True)
CHARTS.mkdir(exist_ok=True)


def won(x: float) -> str:
    return f"{x:,.0f}원"
