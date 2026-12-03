"""
test_order: 연결 시험 — 증권사 모의 계좌로 주문이 정말 나가는지 1주를 사고 바로 팔아 본다.

  1 시험 전 잔고      broker.cash · positions
  2 사는 주문 접수    broker.send("BUY", 종목, 1) 한 번만 → 주문번호
  3 체결             broker.status 로 2초 간격 10번까지 (약 20초) 물어본다
  4 파는 주문 접수    3 에서 체결을 확인했을 때만 broker.send("SELL", 종목, 1) 한 번만
  5 체결             3 과 같이 물어본다
  6 시험 뒤 잔고      그 종목 수량이 시험 전과 같은지 본다 (이미 들고 있던 종목이면 그 수량으로 돌아와야 한다)

지키는 것
  · 증권사 모의 계좌(ORDER_BROKER=kiwoom · kis)에서만 한다. 연습 계좌 · 실전 창구면 이유만 알리고 아무것도 하지 않는다
  · 때 · 창구 확인은 guard.check 의 STOP · MOCK · TIME 줄을 그대로 쓴다 (비상 정지 · 모의 창구 · 평일 장 시간)
  · 주문은 한 번씩만 보낸다. 답이 없으면(BrokerTimeout) 다시 보내지 않고 잔고만 조회한 뒤 확인할 곳을 알려 준다
  · 내 전략의 장부(ledger)는 건드리지 않는다. 시험 기록은 out/test_orders.log 에 따로 남긴다
  · 끝났을 때 수량이 시험 전과 다르면 크게 알린다 (증권사 앱에서 직접 정리해야 하고, 그 전에는 하루 루틴이 멈춘다)

실행  python test_order.py          삼성전자(005930) 1주
      python test_order.py 000660   다른 종목 1주
"""
from __future__ import annotations

import datetime as dt
import sys
import time
from typing import Callable

import guard
import rule as R
import settings
from broker import BrokerError, BrokerTimeout, get_broker, label
from ledger import Ledger

MOCK_BROKERS = ("kiwoom", "kis")            # 증권사 모의 계좌만 시험한다
DEFAULT_CODE = "005930"                     # 삼성전자
FILL_TRIES, FILL_GAP = 10, 2.0              # 체결은 2초 간격으로 10번까지 물어본다 (약 20초)
SETTLE_TRIES = 3                            # 시험 뒤 잔고가 다르면 2초 쉬고 다시 물어본다 (증권사 잔고가 늦게 바뀔 때)
LOG = settings.OUT / "test_orders.log"      # 시험 기록 (장부와 따로)
WEEK = "월화수목금토일"


def refuse_name(name: str) -> str | None:
    """창구 이름만 보고 거절할 이유. 증권사 모의 계좌면 None."""
    if name in MOCK_BROKERS:
        return None
    if name.startswith("paper"):
        return (f"지금 창구는 {label(name)}입니다. 내 컴퓨터 안의 파일이라 증권사로는 주문이 나가지 않습니다. "
                "연결 시험은 증권사 모의 계좌(.env 의 ORDER_BROKER=kiwoom 또는 kis)에서만 합니다.")
    return (f"지금 창구는 {label(name)}입니다. 증권사 모의 계좌가 아니라 시험하지 않습니다. "
            "연결 시험은 키움증권 · 한국투자증권 모의투자(.env 의 ORDER_BROKER=kiwoom 또는 kis)에서만 합니다.")


def refuse(broker, now: dt.datetime) -> str | None:
    """시험하면 안 되는 이유를 한 줄로. 없으면 None. guard.check 의 STOP · MOCK · TIME 줄을 그대로 쓴다."""
    why = refuse_name(broker.name)
    if why:
        return why
    lines = guard.check(None, broker, Ledger(":memory:"), now, now.date().isoformat(), verify_file=False)   # 장부는 빈 임시 장부
    bad = {n: d for n, ok, d in lines if n in ("STOP", "MOCK", "TIME") and not ok}
    out = []
    if "STOP" in bad:
        out.append("STOP 파일이 있습니다 (비상 정지 중에는 시험 주문도 내지 않습니다)")
    if "MOCK" in bad:
        out.append(f"모의 창구가 아닙니다 ({bad['MOCK']})")
    if "TIME" in bad:
        out.append(f"평일 장 시간이 아닙니다: {bad['TIME']}")
    return " / ".join(out) or None


def head(name: str, mock: bool | None, now: dt.datetime, code: str) -> str:
    return (f"═══ 연결 시험 · 창구 {label(name, mock)} · {now:%Y-%m-%d} ({WEEK[now.weekday()]}) {now:%H:%M} · "
            f"{R.load_watchlist().get(code, code)}({code}) 1주 사고 바로 팔기")


def _log(text: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M:%S}  {text}\n")


def _wait_fill(broker, order_no: str, code: str) -> dict:
    st = {"status": "SUBMITTED", "fill_qty": 0, "fill_price": 0.0}
    for i in range(FILL_TRIES):
        try:
            st = broker.status(order_no, code)
        except Exception as e:                        # 조회가 실패해도 주문은 다시 보내지 않는다. 다음 차례에 다시 묻는다
            st = {"status": f"조회 실패 ({e})", "fill_qty": 0, "fill_price": 0.0}
        if st["status"] == "FILLED":
            break
        if i < FILL_TRIES - 1:
            time.sleep(FILL_GAP)
    return st


def _held(broker, code: str) -> tuple[float | None, int | None, str]:
    try:
        return broker.cash(), broker.positions().get(code, 0), ""
    except Exception as e:                            # 조회만 실패한 것. 주문은 다시 보내지 않는다
        return None, None, str(e)


def run(broker, code: str, now: dt.datetime, say: Callable[[str], None] = print) -> bool:
    """연결 시험 한 번. 깨끗이 끝나면(사고 · 팔고 · 수량이 시험 전과 같음) True."""
    name = R.load_watchlist().get(code, code)

    def line(text: str) -> None:
        say(text)
        _log(text)

    line(head(broker.name, broker.is_mock, now, code))
    try:
        why = refuse(broker, now)
    except Exception as e:                            # 창구 조회가 실패하면 시험하지 않는다
        why = f"창구에 묻지 못했습니다 ({e})"
    if why:
        line(f"  시험하지 않습니다: {why}")
        line("  주문은 한 건도 보내지 않았습니다.")
        return False
    say(f"  장부(ledger)는 건드리지 않습니다. 시험 기록은 {LOG.relative_to(settings.ROOT)}")

    cash0, before, err = _held(broker, code)
    if err:
        line(f"  1 시험 전 잔고     조회 실패: {err}")
        line("  잔고를 모르면 시험 뒤와 견줄 수 없어 주문하지 않습니다.")
        return False
    line(f"  1 시험 전 잔고     현금 {cash0:,.0f}원 · {name} {before}주")

    clean = False
    try:                                                       # 사는 주문: 한 번만
        no = broker.send("BUY", code, 1)
    except BrokerTimeout as e:
        line(f"  2 사는 주문        답이 없습니다 ({e}). 접수됐을 수 있어 다시 보내지 않습니다.")
        time.sleep(FILL_GAP)
        return _finish(broker, code, name, before, clean, line, f"오늘 {name} 매수 1주")
    except BrokerError as e:
        line(f"  2 사는 주문 거절   {e}")
        line("  주문이 접수되지 않았습니다. 잔고는 그대로입니다. 위 이유를 고친 뒤 다시 합니다.")
        return False
    line(f"  2 사는 주문 접수   주문번호 {no}")
    st = _wait_fill(broker, no, code)
    if st["status"] != "FILLED":
        line(f"  3 체결 확인 못 함  {FILL_TRIES * FILL_GAP:.0f}초 동안 {st['status']} (체결 {st.get('fill_qty', 0)}주). "
             "파는 주문은 내지 않습니다.")
        return _finish(broker, code, name, before, clean, line, f"주문번호 {no} (매수 1주)")
    line(f"  3 체결             {st['fill_qty']}주 @ {st['fill_price']:,.0f}원")

    try:                                                       # 파는 주문: 체결을 확인한 뒤에만, 한 번만
        no2 = broker.send("SELL", code, 1)
    except BrokerTimeout as e:
        line(f"  4 파는 주문        답이 없습니다 ({e}). 접수됐을 수 있어 다시 보내지 않습니다.")
        time.sleep(FILL_GAP)
        return _finish(broker, code, name, before, clean, line, f"오늘 {name} 매도 1주")
    except BrokerError as e:
        line(f"  4 파는 주문 거절   {e}")
        return _finish(broker, code, name, before, clean, line, f"오늘 {name} 매도 1주")
    line(f"  4 파는 주문 접수   주문번호 {no2}")
    st2 = _wait_fill(broker, no2, code)
    if st2["status"] == "FILLED":
        line(f"  5 체결             {st2['fill_qty']}주 @ {st2['fill_price']:,.0f}원")
        clean = True
    else:
        line(f"  5 체결 확인 못 함  {FILL_TRIES * FILL_GAP:.0f}초 동안 {st2['status']} (체결 {st2.get('fill_qty', 0)}주)")
    return _finish(broker, code, name, before, clean, line, f"주문번호 {no2} (매도 1주)")


def _finish(broker, code: str, name: str, before: int, clean: bool, line, what: str) -> bool:
    """6 시험 뒤 잔고: 수량이 시험 전과 같은지. 다르면 크게 알린다."""
    for i in range(SETTLE_TRIES):
        cash1, after, err = _held(broker, code)
        if after == before or i == SETTLE_TRIES - 1:
            break
        time.sleep(FILL_GAP)
    if err:
        line(f"  6 시험 뒤 잔고     조회 실패: {err}")
        line(f"  → 증권사 앱의 잔고에서 {name} 수량이 시험 전 {before}주와 같은지 직접 확인합니다.")
        return False
    line(f"  6 시험 뒤 잔고     현금 {cash1:,.0f}원 · {name} {after}주"
         + (" (시험 전과 같은 수량)" if after == before else f" (시험 전 {before}주)"))
    if after != before:
        gap = after - before
        todo = (f"증권사 앱에서 남은 {name} {gap}주를 직접 팔아야 합니다." if gap > 0
                else f"증권사 앱에서 {name} {-gap}주가 왜 줄었는지 확인합니다.")
        bar = "!" * 64
        for text in (bar, f"  잔고가 시험 전과 다릅니다: {name} {before}주 → {after}주", f"  {todo}",
                     f"  증권사 앱의 주문 내역(체결 · 미체결)도 봅니다 — {what}. 미체결로 남아 있으면 앱에서 취소합니다.",
                     "  그 전에는 하루 루틴(run_daily.py)이 \"장부와 잔고가 다릅니다\" 로 멈춥니다.", bar):
            line(text)
        line("RESULT: FAIL (잔고가 시험 전과 다름)")
        return False
    if not clean:
        line("  수량은 시험 전과 같지만 시험이 끝까지 가지 않았습니다.")
        line(f"  → 증권사 앱의 주문 내역(체결 · 미체결)을 봅니다 — {what}. 미체결로 남아 있으면 앱에서 취소하고,")
        line("    나중에 체결돼 주식이 남으면 앱에서 직접 팝니다. 그 전에는 하루 루틴이 \"장부와 잔고가 다릅니다\" 로 멈춥니다.")
        line("RESULT: FAIL")
        return False
    line("RESULT: OK — 주문이 증권사 모의 계좌로 나가고 체결됩니다. 잔고는 시험 전과 같은 수량입니다.")
    return True


def main() -> int:
    code = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_CODE
    if not (len(code) == 6 and code.isdigit()):
        print(f"종목 코드는 숫자 여섯 자리입니다: {code!r} (예: python test_order.py 005930)")
        return 1
    now = dt.datetime.now()
    why = refuse_name(settings.ORDER_BROKER)
    if why:                                                    # 연습 계좌 · 실전 창구: 창구를 열지도 않는다
        for text in (head(settings.ORDER_BROKER, None, now, code), f"  시험하지 않습니다: {why}", "  주문은 한 건도 보내지 않았습니다."):
            print(text)
            _log(text)
        return 1
    try:
        broker = get_broker()
    except Exception as e:                                     # 키가 없거나 모양이 다를 때 (키움은 KiwoomError)
        print(f"{head(settings.ORDER_BROKER, None, now, code)}\n  창구를 열지 못했습니다: {e}")
        return 1
    return 0 if run(broker, code, now) else 1


if __name__ == "__main__":
    sys.exit(main())
