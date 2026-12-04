"""
ledger: 장부. 신호·주문·체결·메모를 전부 여기 한 파일에 남긴다 (창구마다 하나. paper 는 out/ledger.sqlite, 나머지는 out/ledger_창구이름.sqlite).

  signals  "언제, 어느 종목에, 왜 신호가 났나"     같은 신호는 한 번만 적힌다 (중복 알림 방지)
  orders   "무엇을 주문했고 어떻게 됐나"           같은 날·같은 종목·같은 방향은 한 번만 (중복 주문 방지)
  notes    "그때 내 판단은 무엇이었나"             시크릿 노트 (복기용 메모)
  runs     "하루 루틴이 언제 돌았고 어떻게 끝났나"
  equity   "그날 저녁 내 자산은 얼마였나"

주문 상태:  BLOCKED 검문소에서 막힘 / DECLINED 내가 거절
            / SUBMITTED 접수됨(주문번호 받음) → FILLED 체결됨 / FAILED 실패 / UNKNOWN 응답 못 받음
            (계획 단계는 장부에 적지 않는다. 계획은 plan.py 의 계획서에만 있다)
            접수 ≠ 체결. 장부의 수량은 FILLED 만 센다.
"""
from __future__ import annotations

import datetime as dt
import sqlite3
from pathlib import Path

import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (key TEXT PRIMARY KEY, date TEXT, symbol TEXT, name TEXT, action TEXT,
    reason TEXT, signal_date TEXT, notified INTEGER DEFAULT 0, created_at TEXT);
CREATE TABLE IF NOT EXISTS orders (key TEXT PRIMARY KEY, date TEXT, symbol TEXT, name TEXT, side TEXT, qty INTEGER,
    ref_price REAL, status TEXT, broker TEXT, order_no TEXT, fill_qty INTEGER DEFAULT 0, fill_price REAL DEFAULT 0,
    fee REAL DEFAULT 0, tax REAL DEFAULT 0, reason TEXT, signal_date TEXT, note TEXT, created_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, symbol TEXT, text TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT, started TEXT, finished TEXT, status TEXT, message TEXT);
CREATE TABLE IF NOT EXISTS equity (date TEXT PRIMARY KEY, cash REAL, stock REAL, total REAL);
"""


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


class Ledger:
    def __init__(self, path: Path | str | None = None):
        self.path = Path(path or settings.LEDGER_DB)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(self.path)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)

    # ── 신호 ──────────────────────────────────────────────
    def add_signal(self, date: str, symbol: str, name: str, action: str, reason: str, signal_date: str) -> bool:
        """새 신호면 True, 이미 적힌 신호면 False (같은 종목·같은 판단일·같은 행동은 하나의 신호)."""
        key = f"{signal_date}:{symbol}:{action}"
        cur = self.con.execute("INSERT OR IGNORE INTO signals VALUES (?,?,?,?,?,?,?,0,?)",
                               (key, date, symbol, name, action, reason, signal_date, _now()))
        self.con.commit()
        return cur.rowcount == 1

    def unnotified(self) -> list[sqlite3.Row]:
        return self.con.execute("SELECT * FROM signals WHERE notified=0 ORDER BY created_at").fetchall()

    def mark_notified(self, key: str) -> None:
        self.con.execute("UPDATE signals SET notified=1 WHERE key=?", (key,)); self.con.commit()

    # ── 주문 ──────────────────────────────────────────────
    @staticmethod
    def order_key(date: str, symbol: str, side: str) -> str:
        return f"{date}:{symbol}:{side}"

    def get_order(self, key: str) -> sqlite3.Row | None:
        return self.con.execute("SELECT * FROM orders WHERE key=?", (key,)).fetchone()

    def upsert_order(self, o: dict, status: str, **extra) -> None:
        key = self.order_key(o["date"], o["symbol"], o["side"])
        if self.get_order(key) is None:
            self.con.execute(
                "INSERT INTO orders (key,date,symbol,name,side,qty,ref_price,status,broker,reason,signal_date,created_at,updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (key, o["date"], o["symbol"], o["name"], o["side"], o["qty"], o["ref_price"], status,
                 extra.get("broker", ""), o.get("reason", ""), o.get("signal_date", ""), _now(), _now()))
        sets = {"status": status, "updated_at": _now(), **extra}
        self.con.execute(f"UPDATE orders SET {', '.join(k + '=?' for k in sets)} WHERE key=?", (*sets.values(), key))
        self.con.commit()

    def orders(self, date: str | None = None) -> list[sqlite3.Row]:
        if date:
            return self.con.execute("SELECT * FROM orders WHERE date=? ORDER BY created_at", (date,)).fetchall()
        return self.con.execute("SELECT * FROM orders ORDER BY date, created_at").fetchall()

    def sent_today(self, date: str) -> int:
        return self.con.execute("SELECT COUNT(*) FROM orders WHERE date=? AND status IN ('SUBMITTED','FILLED','UNKNOWN')",
                                (date,)).fetchone()[0]

    # ── 장부에서 계산하는 값 (FILLED 만) ─────────────────────────
    def fills(self, symbol: str | None = None) -> list[sqlite3.Row]:
        q = "SELECT * FROM orders WHERE status='FILLED'" + (" AND symbol=?" if symbol else "") + " ORDER BY date, created_at"
        return self.con.execute(q, (symbol,) if symbol else ()).fetchall()

    def position(self, symbol: str) -> int:
        return sum(r["fill_qty"] if r["side"] == "BUY" else -r["fill_qty"] for r in self.fills(symbol))

    def entry_date(self, symbol: str) -> str | None:
        """지금 들고 있으면 마지막으로 산 날짜, 아니면 None"""
        if self.position(symbol) <= 0:
            return None
        buys = [r for r in self.fills(symbol) if r["side"] == "BUY"]
        return buys[-1]["date"] if buys else None

    def slot_cash(self, symbol: str, slot: float) -> float:
        """이 종목 칸에 남은 현금 = 한 칸 − 산 돈 + 판 돈 (수수료·세금 포함)"""
        cash = float(slot)
        for r in self.fills(symbol):
            amount = r["fill_qty"] * r["fill_price"]
            cash += -(amount + r["fee"]) if r["side"] == "BUY" else (amount - r["fee"] - r["tax"])
        return cash

    # ── 메모·실행 기록·자산 ───────────────────────────────────
    def add_note(self, date: str, symbol: str, text: str) -> None:
        self.con.execute("INSERT INTO notes (date,symbol,text,created_at) VALUES (?,?,?,?)", (date, symbol, text, _now()))
        self.con.commit()

    def start_run(self, date: str) -> int:
        cur = self.con.execute("INSERT INTO runs (date,started,status) VALUES (?,?,?)", (date, _now(), "RUNNING"))
        self.con.commit()
        return cur.lastrowid

    def end_run(self, run_id: int, status: str, message: str) -> None:
        self.con.execute("UPDATE runs SET finished=?, status=?, message=? WHERE id=?", (_now(), status, message, run_id))
        self.con.commit()

    def save_equity(self, date: str, cash: float, stock: float) -> None:
        self.con.execute("INSERT OR REPLACE INTO equity VALUES (?,?,?,?)", (date, cash, stock, cash + stock))
        self.con.commit()

    def last_equity(self, before: str) -> float | None:
        """before(YYYY-MM-DD) 전에 적힌 마지막 저녁 자산. 없으면 None (하루 손실 한도 계산용)"""
        row = self.con.execute("SELECT total FROM equity WHERE date < ? ORDER BY date DESC LIMIT 1", (before,)).fetchone()
        return float(row[0]) if row else None

    def table(self, name: str):
        import pandas as pd
        return pd.read_sql(f"SELECT * FROM {name}", self.con)


if __name__ == "__main__":
    led = Ledger()
    print(f"═══ 장부 {led.path}")
    for t in ("signals", "orders", "notes", "runs", "equity"):
        print(f"  {t:<8} {led.con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>5}건")
    rows = led.orders()[-10:]
    if rows:
        print("\n■ 최근 주문")
        for r in rows:
            print(f"  {r['date']} {r['name']}({r['symbol']}) {r['side']:<4} {r['qty']:>4}주  {r['status']:<9} "
                  f"체결 {r['fill_qty']}주 @ {r['fill_price']:,.0f}  {r['note'] or ''}")
