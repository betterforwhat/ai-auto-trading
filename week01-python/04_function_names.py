"""
04_function_names: PART 3 부터 쓸 함수 세 개의 이름과 모양을 미리 본다.

여기서는 일부러 아주 단순하게 만들었다. PART 3 에서 같은 이름으로 제대로 다시 쓴다.
실행: python 04_function_names.py
"""
import pandas as pd


def signal(df: pd.DataFrame) -> str:
    """표(df)를 받아 '매수 신호' 또는 '대기' 를 돌려준다. (20일 고가 돌파)"""
    today = df["close"].iloc[-1]
    high20 = max(df["high"].iloc[-21:-1])
    return "매수 신호" if today > high20 else "대기"


def position_size(cash: int, price: int) -> int:
    """가진 돈(cash)과 가격(price)으로 몇 주 살 수 있나. 원 단위 이하는 버린다."""
    return cash // price


def should_stop(pnl: float) -> bool:
    """pnl(고점 대비 등락률, -0.12 = -12%)이 -10% 이하이면 True (팔아야 한다)."""
    return pnl <= -0.10


if __name__ == "__main__":
    from pathlib import Path

    prices = pd.read_csv(Path(__file__).resolve().parent / "data" / "prices.csv", dtype={"symbol": str})
    samsung = prices[prices["symbol"] == "005930"].sort_values("date")
    print("signal(삼성전자)        ", signal(samsung))
    print("position_size(1,000,000원, 276,000원)", position_size(1_000_000, 276_000), "주")
    print("should_stop(-0.05)      ", should_stop(-0.05))
    print("should_stop(-0.12)      ", should_stop(-0.12))
