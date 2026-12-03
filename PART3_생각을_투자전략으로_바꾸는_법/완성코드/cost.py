"""
cost: 사고팔 때 실제로 오가는 돈. 백테스트와 가상 증권사가 같은 계산을 쓴다.

  살 때   나가는 돈 = 수량 × 체결가 × (1 + 수수료)
  팔 때   들어오는 돈 = 수량 × 체결가 × (1 − 수수료 − 세금)
  체결가  시가보다 살 때는 조금 비싸게, 팔 때는 조금 싸게 (슬리피지)
"""
from __future__ import annotations

import math

import settings


def fill_price(side: str, ref_price: float, slippage: float | None = None) -> float:
    """시장가 주문이 체결될 것으로 보는 값. side: 'BUY' | 'SELL'"""
    s = settings.SLIPPAGE if slippage is None else slippage
    return ref_price * (1 + s) if side == "BUY" else ref_price * (1 - s)


def max_qty(cash: float, price: float, fee: float | None = None) -> int:
    """cash 로 살 수 있는 최대 수량 (수수료 포함해서 모자라지 않게)."""
    f = settings.FEE_RATE if fee is None else fee
    return max(0, math.floor(cash / (price * (1 + f))))


def buy(qty: int, price: float, fee: float | None = None) -> tuple[float, float]:
    """(나가는 돈, 그중 수수료)"""
    f = settings.FEE_RATE if fee is None else fee
    amount = qty * price
    return amount * (1 + f), amount * f


def sell(qty: int, price: float, fee: float | None = None, tax: float | None = None) -> tuple[float, float, float]:
    """(들어오는 돈, 수수료, 세금)"""
    f = settings.FEE_RATE if fee is None else fee
    t = settings.SELL_TAX_RATE if tax is None else tax
    amount = qty * price
    return amount * (1 - f - t), amount * f, amount * t
