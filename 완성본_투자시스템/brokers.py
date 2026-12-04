"""
brokers: 여러 증권사 창구를 한 번에 본다. 국내 주식만. **조회만 한다** (주문을 보내는 함수는 부르지 않는다).

  .env 의 BROKERS=paper,kiwoom,kis 처럼 쉼표로 적은 창구를 전부 쓴다. 없으면 지금처럼 ORDER_BROKER 하나만.
  창구마다 한 줄: 이름 · 모의인지 · 주문 가능 현금 · 들고 있는 종목 수 · 주식 평가 금액 · 합계. 맨 아래에 모든 창구의 합계.
  한 창구가 답을 못 해도 멈추지 않는다. 그 줄에 이유를 적고 나머지는 그대로 보여 준다.

  장부는 창구마다 하나다 (settings.ledger_name). 어떤 길로 골라도 같은 파일을 쓴다
    paper          out/ledger.sqlite
    그 밖의 창구   out/ledger_창구이름.sqlite   (예: out/ledger_kis.sqlite · out/ledger_kiwoom_live.sqlite)

계산은 새로 하지 않는다. 창구를 여는 것은 broker.get_broker, 현금 · 보유 · 가격은 각 창구의 cash · positions · price 그대로.

보여 주는 이름은 우리말로 (label): paper → 연습 계좌, paper2 → 연습 계좌 2, kiwoom → 키움증권 (모의), kis → 한국투자증권 (모의),
  kiwoom_live → 키움증권 (실전), kis_live → 한국투자증권 (실전), kb → KB증권 (조회만), fakelive → 가짜 실전 (시험용).
  .env 에 적는 이름(paper, kiwoom, kis, kiwoom_live …)은 그대로다. 만든 창구는 broker.py 맨 아래 '창구 표'에 있다.
  보여 주는 순서는 증권사가 위, 연습 계좌가 맨 아래 (ordered). run_daily.py --all 이 도는 순서는 BROKERS 에 적은 순서 그대로.

실행  python brokers.py
"""
from __future__ import annotations

import contextlib
from pathlib import Path

import settings
from broker import NAMES, BrokerError, get_broker
from broker import label  # 보여 주는 이름은 broker.py 의 label 한 곳에서


PRACTICE = ("paper", "paper2", "fakelive")     # 내 컴퓨터 안의 연습용 창구 → 보여 줄 때 맨 아래
# 보여 주는 이름(label)은 broker.py 의 label 하나를 불러 쓴다 (위의 import)


def ordered(items: list, key=lambda x: x):
    """증권사가 위, 연습 계좌가 맨 아래. 같은 묶음 안에서는 BROKERS 에 적은 순서 그대로."""
    return sorted(items, key=lambda x: key(x) in PRACTICE)


def names() -> list[str]:
    """.env 의 BROKERS. 없으면 ORDER_BROKER 하나만."""
    return list(dict.fromkeys(settings.BROKERS)) or [settings.ORDER_BROKER]


def ledger_path(name: str) -> Path:
    """그 창구의 장부 파일. 창구 하나에 장부 하나 (settings.ledger_name). ORDER_BROKER 로 골랐든 아니든 같은 파일이다."""
    return settings.OUT / settings.ledger_name(name)


@contextlib.contextmanager
def use(name: str):
    """이 안에서는 그 창구가 ORDER_BROKER 인 것처럼 돈다 (창구 · 장부만 바꾼다. 한도 · STOP · 실전 스위치는 그대로)."""
    keep = settings.ORDER_BROKER, settings.LEDGER_DB
    path = ledger_path(name)
    settings.ORDER_BROKER, settings.LEDGER_DB = name, path
    try:
        yield
    finally:
        settings.ORDER_BROKER, settings.LEDGER_DB = keep


def summary(name: str, as_of: str | None = None) -> dict:
    """창구 하나의 한 줄. 답을 못 하면 error 에 이유를 적는다. 조회(cash · positions · price)만 부른다."""
    row = {"name": name, "mock": None, "read_only": False, "cash": None, "count": None, "stock": None, "total": None, "error": ""}
    if name not in NAMES:                                      # 예: kb — 나중에 창구를 붙일 자리
        row["error"] = f"이 창구는 아직 만들지 않았습니다 (만든 창구: {' · '.join(NAMES)})"
        return row
    try:
        b = get_broker(name, as_of=as_of)
        row["mock"], row["read_only"] = b.is_mock, bool(getattr(b, "read_only", False))
        cash, pos = b.cash(), b.positions()
        stock = sum(qty * b.price(code) for code, qty in pos.items())
        row.update(cash=cash, count=len(pos), stock=stock, total=cash + stock)
    except (BrokerError, SystemExit) as e:
        row["error"] = str(e)
    except Exception as e:                                     # 연결이 끊김 등: 파이썬 오류 대신 이유 한 줄
        row["error"] = f"{type(e).__name__}: {str(e)[:120]}"
    return row


def summarize(as_of: str | None = None) -> list[dict]:
    return [summary(n, as_of) for n in names()]


def kind(r: dict) -> str:
    """구분 글자: 모의 · 실전 · 실전 · 조회만 (창구를 열지 못했으면 -)"""
    if r["mock"] is None:
        return "-"
    return "모의" if r["mock"] else ("실전 · 조회만" if r.get("read_only") else "실전")


def total(rows: list[dict]) -> dict:
    ok = [r for r in rows if not r["error"]]
    return {"name": "합계", "cash": sum(r["cash"] for r in ok), "count": sum(r["count"] for r in ok),
            "stock": sum(r["stock"] for r in ok), "total": sum(r["total"] for r in ok),
            "answered": len(ok), "all": len(rows)}


def last_run(name: str) -> tuple[str, str] | None:
    """그 창구 장부의 마지막 하루 루틴 (상태, 메시지). 장부를 읽기 전용으로 연다 (바꾸지 않는다)."""
    import sqlite3
    path = ledger_path(name)
    if not path.exists():
        return None
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        row = con.execute("SELECT status, message FROM runs WHERE finished IS NOT NULL ORDER BY id DESC LIMIT 1").fetchone()
    except sqlite3.Error:
        row = None
    con.close()
    return (row[0], row[1]) if row else None


def line(r: dict) -> str:
    """점검표에 쓰는 창구 한 줄"""
    if r["error"]:
        return f"- {label(r['name'], r['mock'])} · 답 없음: {r['error']}"
    return (f"- {label(r['name'], r['mock'])} · 현금 {r['cash']:,.0f} · {r['count']}종목 · "
            f"주식 {r['stock']:,.0f} · 합계 {r['total']:,.0f}원")


def _w(s: str) -> int:
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in s)       # 한글은 두 칸


def _pad(s: str, width: int) -> str:
    return s + " " * max(0, width - _w(s))


def _rpad(s: str, width: int) -> str:
    return " " * max(0, width - _w(s)) + s


def show(rows: list[dict]) -> None:
    src = "BROKERS" if settings.BROKERS else "ORDER_BROKER (BROKERS 없음)"
    print(f"═══ 내 창구들 · {len(rows)}곳 · {src}")
    print(f"  {_pad('창구', 22)}{_pad('설정 이름', 10)}{_rpad('주문 가능 현금', 17)}{_rpad('종목', 6)}{_rpad('주식 평가', 17)}{_rpad('합계', 19)}")
    for r in ordered(rows, key=lambda r: r["name"]):
        head = f"  {_pad(label(r['name'], r['mock']), 22)}{_pad(r['name'], 10)}"
        if r["error"]:
            print(f"{head}답 없음 · {r['error']}")
            continue
        print(f"{head}{r['cash']:>15,.0f}원{r['count']:>4}개{r['stock']:>15,.0f}원{r['total']:>17,.0f}원")
    t = total(rows)
    print("  " + "─" * 88)
    note = "" if t["answered"] == t["all"] else f"   (답한 {t['answered']}곳만 더함)"
    print(f"  {_pad('합계', 32)}{t['cash']:>15,.0f}원{t['count']:>4}개{t['stock']:>15,.0f}원{t['total']:>17,.0f}원{note}")
    if any(r["name"] in ("paper", "paper2") for r in rows):
        print("  연습 계좌 = 내 컴퓨터 안의 연습용 계좌입니다. 증권사와 연결되지 않습니다.")


if __name__ == "__main__":
    rows = summarize()
    show(rows)
    raise SystemExit(0 if all(not r["error"] for r in rows) else 1)
