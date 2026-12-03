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
# paper    = 내 컴퓨터 안의 연습 계좌 (돈·API 키 필요 없음, 연습용)
# kiwoom   = 키움 모의투자 서버 (모의투자 키 필요)
# kis      = 한국투자 모의투자 서버 (모의투자 키 · 계좌번호 필요)
# fakelive = 시험용 가짜 실전 창구 (내 컴퓨터 안에서만. 실전 스위치를 돈 없이 시험할 때)
ORDER_BROKER = (os.getenv("ORDER_BROKER") or "paper").lower()
# paper2   = 연습용 연습 계좌 하나 더 (paper 와 같은 계산, 계좌 파일만 따로)
# kb       = KB증권 (모의투자가 없는 실제 계좌. 조회만 하고 주문은 거절)
# 여러 창구를 한 번에: BROKERS=paper,kiwoom,kis 처럼 쉼표로 (brokers.py · run_daily.py --all). 없으면 ORDER_BROKER 하나만
BROKERS = [b.strip().lower() for b in (os.getenv("BROKERS") or "").split(",") if b.strip()]

# ── 실전 스위치 (기본은 꺼짐) ─────────────────────────────────
# 모의가 아닌 창구로 주문하려면 .env 에 아래 세 줄이 모두 있어야 한다. 하나라도 없으면 검문소 [2] MOCK 에서 막힌다.
#   LIVE_TRADING=yes                실전임을 내 손으로 적는 줄
#   LIVE_MAX_ORDER_KRW=금액         실전 한 건 한도(원). 금액은 내가 정한다 (이 파일은 정해 주지 않는다)
#   LIVE_MAX_DAILY_LOSS_KRW=금액    실전 하루 손실 한도(원). 오늘 잃은 돈이 이만큼 되면 그날은 사는 주문을 막는다
LIVE_TRADING = (os.getenv("LIVE_TRADING") or "").strip().lower() == "yes"
LIVE_MAX_ORDER_KRW = _i("LIVE_MAX_ORDER_KRW", 0)
LIVE_MAX_DAILY_LOSS_KRW = _i("LIVE_MAX_DAILY_LOSS_KRW", 0)
LIVE_READY = LIVE_TRADING and LIVE_MAX_ORDER_KRW > 0 and LIVE_MAX_DAILY_LOSS_KRW > 0     # 세 줄이 다 있을 때만 켜짐
if LIVE_READY:
    MAX_ORDER_KRW = min(MAX_ORDER_KRW, LIVE_MAX_ORDER_KRW)    # 켜지면 주문 크기를 실전 한 건 한도 안으로 줄인다

# ── 파일 위치 ──────────────────────────────────────────────
PRICES_DB = ROOT / "prices.sqlite"        # collect2.py 가 만든 일봉 창고
WATCHLIST = ROOT / "watchlist.csv"
OUT = ROOT / "out"                        # 실행 결과(표·기록)
CHARTS = ROOT / "charts"                  # 그림
LEDGER_DB = OUT / ("ledger_live.sqlite" if LIVE_READY else "ledger.sqlite")   # 주문 장부 (실전은 장부를 따로 쓴다)
PAPER_ACCOUNT = OUT / "paper_account.json"   # 연습 계좌
STOP_FILE = ROOT / "STOP"                 # 이 파일이 있으면 모든 주문이 멈춘다 (비상 정지)

OUT.mkdir(exist_ok=True)
CHARTS.mkdir(exist_ok=True)


def won(x: float) -> str:
    return f"{x:,.0f}원"
