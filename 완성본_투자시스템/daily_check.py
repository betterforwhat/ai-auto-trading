"""
daily_check: 오늘의 점검표. 하루에 한 번 내 전략 전체를 점검해서 알려 준다. 주문은 절대 내지 않는다 (읽기 전용).

  1 확인이 필요한 것   막힌 주문 · 체결을 못 확인한 주문 · 장부와 잔고 차이 (있으면 맨 위)
  2 오늘의 판단        종목마다 산다 · 판다 · 기다린다와 이유 (plan.make_plan 그대로)
  2+ AI 의 의견        종목마다 다음 거래일 예측 한 줄 (ai_opinion 그대로). 기준선을 못 넘으면 '참고하지 않음'. 주문에 쓰지 않는다
  3 들고 있는 것       수량 · 산 값 · 지금 값 · 손익 (장부의 체결 기록 + 창구의 지금 가격)
  4 오늘 낸 주문       장부에 적힌 오늘의 주문과 상태
  5 한도               오늘 주문 몇 건 / 하루 최대 몇 건 · 한 건 한도 (settings.py)
  6 상태               일봉 마지막 날 · 창구 · STOP · 마지막 하루 루틴 결과
  7 창구별             .env 에 BROKERS 가 있을 때만: 창구마다 현금 · 종목 수 · 합계 · 그 창구의 마지막 하루 루틴 (brokers.py 그대로)

계산은 plan.py · ledger.py · broker.py · settings.py 를 그대로 불러 쓴다.
장부는 메모리에 복사해서 읽기 때문에 점검표를 몇 번 돌려도 장부 파일(고른 창구의 장부. settings.LEDGER_DB)은 바뀌지 않는다.

실행  python daily_check.py              지금 시각으로
      python daily_check.py 2026-09-28   그날 아침 09:05 라고 치고 (연습 계좌 연습)
      run_daily.py 가 끝날 때(잘 끝났든 멈췄든) 한 번 자동으로 보낸다.
"""
from __future__ import annotations

import datetime as dt
import sqlite3
import sys

import ai_opinion
import notify
import plan as P
import settings
from broker import get_broker, label
from ledger import Ledger

WORD = {"BUY": "산다", "SELL": "판다", "STAY": "기다린다"}
SIDE = {"BUY": "매수", "SELL": "매도"}
STATUS = {"FILLED": "체결", "SUBMITTED": "접수·체결 미확인", "DECLINED": "승인 거절", "BLOCKED": "검문소에서 막힘",
          "FAILED": "실패", "UNKNOWN": "응답 없음"}
LIMIT = 4096                                           # 텔레그램 메시지 한 통의 글자 수 한도


def read_only_ledger() -> Ledger:
    """진짜 장부를 읽기 전용으로 열어 메모리에 복사한다. plan.make_plan 이 신호를 적어도 진짜 장부는 그대로다."""
    mem = Ledger(":memory:")
    if settings.LEDGER_DB.exists():
        src = sqlite3.connect(f"file:{settings.LEDGER_DB}?mode=ro", uri=True)
        src.backup(mem.con)
        src.close()
    return mem


def holding(ledger: Ledger, code: str) -> tuple[int, float]:
    """지금 들고 있는 수량과 산 값(평균 체결가). 장부의 FILLED 만 쓴다."""
    qty, cost = 0, 0.0
    for r in ledger.fills(code):
        if r["side"] == "BUY":
            qty += r["fill_qty"]; cost += r["fill_qty"] * r["fill_price"]
        elif qty:
            cost *= (qty - r["fill_qty"]) / qty; qty -= r["fill_qty"]
    return qty, (cost / qty if qty else 0.0)


def build(today: str, now: dt.datetime, practice: bool) -> str:
    ledger = read_only_ledger()
    lines = [f"[오늘의 점검표] {today} {now:%H:%M}" + (" (연습)" if practice else "")]
    try:
        broker = get_broker(as_of=today if practice else None)
        plan = P.make_plan(today, broker, ledger, save=False)
    except BaseException as e:                         # 창구를 못 열었거나 일봉이 없으면: 이유만 적고 끝
        return "\n".join(lines + ["", "■ 확인이 필요한 것", f"- 점검표를 만들지 못했습니다: {e}"])

    # 1 확인이 필요한 것
    todo = [f"- 장부와 잔고가 다릅니다: {w}" for w in plan["warnings"]]
    for r in ledger.orders():
        if r["status"] in ("UNKNOWN", "SUBMITTED"):
            todo.append(f"- 체결을 못 확인한 주문: {r['date']} {r['name']} {SIDE[r['side']]} {r['qty']}주 "
                        f"({STATUS[r['status']]}) → python order.py --reconcile")
        elif r["date"] == today and r["status"] in ("BLOCKED", "FAILED"):
            todo.append(f"- 막힌 주문: {r['name']} {SIDE[r['side']]} {r['qty']}주 ({STATUS[r['status']]}) · {r['note'] or ''}".rstrip(" ·"))
    lines += ["", "■ 확인이 필요한 것"] + (todo or ["- 없음"])

    # 2 오늘의 판단
    lines += ["", f"■ 오늘의 판단 (일봉 {plan['signal_date']} 까지)"]
    lines += [f"- {it['name']}: {WORD[it['action']]} · {it['reason']}" for it in plan["items"]]

    # 2+ AI 의 의견 (참고만. 주문을 바꾸지 않는다)
    ops = ai_opinion.opinions(today)
    lines += ["", "■ AI 의 의견 (참고만)"]
    for it in plan["items"]:
        op = ops.get(it["symbol"])
        lines.append(f"- {it['name']}: " + (op["line"] if op else "일봉이 모자라 의견 없음 → 참고하지 않음"))

    # 3 들고 있는 것
    lines += ["", "■ 들고 있는 것"]
    held = [(it, *holding(ledger, it["symbol"])) for it in plan["items"]]
    held = [(it, q, avg) for it, q, avg in held if q]
    for it, q, avg in held:
        px = broker.price(it["symbol"])
        lines.append(f"- {it['name']} {q}주 · 산 값 {avg:,.0f} · 지금 {px:,.0f} · 손익 {q * (px - avg):+,.0f}원 ({px / avg - 1:+.2%})")
    if not held:
        lines.append("- 없음")

    # 4 오늘 낸 주문
    lines += ["", "■ 오늘 낸 주문"]
    today_orders = ledger.orders(today)
    for r in today_orders:
        done = f" · 체결 {r['fill_qty']}주 @ {r['fill_price']:,.0f}" if r["fill_qty"] else ""
        lines.append(f"- {r['name']} {SIDE[r['side']]} {r['qty']}주 · {STATUS.get(r['status'], r['status'])}"
                     f" · {r['order_no'] or '주문번호 없음'}{done}")
    if not today_orders:
        waiting = ", ".join(f"{o['name']} {SIDE[o['side']]} {o['qty']}주" for o in plan["orders"])
        lines.append("- 없음" + (f" (계획에는 있음: {waiting})" if waiting else ""))

    # 5 한도
    lines += ["", "■ 한도",
              f"- 오늘 주문 {ledger.sent_today(today)}건 / 하루 최대 {settings.MAX_ORDERS_PER_DAY}건 · "
              f"한 건 한도 {settings.MAX_ORDER_KRW:,}원"]

    # 6 상태
    age = (now.date() - dt.date.fromisoformat(plan["signal_date"])).days
    runs = ledger.table("runs")
    runs = runs[runs["finished"].notna()]
    last = (f"{runs.iloc[-1]['status']} · {runs.iloc[-1]['message']}" if not runs.empty else "아직 한 번도 돌지 않음")
    lines += ["", "■ 상태",
              f"- 일봉 마지막 날 {plan['signal_date']} ({age}일 전, 기한 {settings.MAX_DATA_AGE_DAYS}일)",
              f"- 창구 {label(broker.name, broker.is_mock)}",
              f"- STOP {'있음 → 모든 주문이 멈춤' if settings.STOP_FILE.exists() else '없음'}",
              f"- 마지막 하루 루틴 {last}"]

    # 7 창구별 (BROKERS 가 있을 때만. 없으면 예전 점검표와 한 글자도 다르지 않다)
    if settings.BROKERS:
        import brokers
        rows = brokers.summarize(as_of=today if practice else None)
        t = brokers.total(rows)
        lines += ["", f"■ 창구별 (BROKERS {t['all']}곳)"]
        for r in brokers.ordered(rows, key=lambda r: r["name"]):      # 증권사가 위, 연습 계좌가 맨 아래 (보여 주는 순서만)
            run = brokers.last_run(r["name"])
            lines.append(brokers.line(r) + (f" · 마지막 루틴 {run[0]}" if run else " · 루틴 아직 없음"))
        lines.append(f"- 합계 {t['total']:,.0f}원" + ("" if t["answered"] == t["all"] else f" (답한 {t['answered']}곳만)"))
    lines += ["", "이 점검표는 읽기만 합니다. 주문은 내지 않습니다."]
    text = "\n".join(lines)
    if len(text) > LIMIT:                              # 텔레그램 한 통에 들어가게 자른다
        text = text[:LIMIT - 40] + "\n… (길어서 잘림. 전체는 터미널에서 python daily_check.py)"
    return text


def report(today: str | None = None, now: dt.datetime | None = None) -> str:
    """점검표를 만들어 터미널에 보여 주고 notify.send 로도 보낸다. run_daily.py 가 끝날 때 부른다."""
    practice = today is not None and now is not None
    now = now or dt.datetime.now()
    today = today or now.date().isoformat()
    text = build(today, now, practice)
    print(text)
    quiet = not read_only_ledger().orders(today)        # 오늘 낸 주문이 없는 날
    kind = "daily_quiet" if quiet else "daily"           # 알림 설정(alerts.json)이 없으면 둘 다 보낸다 (예전과 같다)
    if not notify.allowed(kind):
        print("→ 알림 설정에서 " + ("주문이 없는 날의 점검표를" if quiet and notify.alert_settings()["daily"] else "매일 점검표를")
              + " 꺼 두어 보내지 않았습니다.")
    elif notify.enabled():
        print("→ 텔레그램으로 보냈습니다." if notify.send(text, kind=kind) else "→ 텔레그램 전송 실패 (위 내용은 터미널에만)")
    else:
        print("→ 텔레그램 설정이 없어 터미널에만 보여 줍니다.")
    if notify.ALERTS_FILE.exists() and notify.allowed("passed"):   # 통과한 종목 요약: 알림 설정 파일이 있고 켜 두었을 때만 한 건 더
        notify.send(passed_text(today, now, practice), kind="passed")
    return text


def passed_text(today: str, now: dt.datetime, practice: bool) -> str:
    """통과한 종목 요약 한 건: 지금 규칙의 사는 조건을 넘은 종목 (plan.make_plan 의 판단 그대로, 장부는 메모리 복사본)."""
    try:
        plan = P.make_plan(today, get_broker(as_of=today if practice else None), read_only_ledger(), save=False)
    except BaseException as e:
        return f"[통과한 종목] {today} · 만들지 못했습니다: {e}"
    hit = [f"- {it['name']}: {it['reason']}" for it in plan["items"] if it["action"] == "BUY"]
    return "\n".join([f"[통과한 종목] {today} (일봉 {plan['signal_date']} 까지)"] + (hit or ["- 없음"])
                     + ["조건을 넘었다는 뜻이고, 사라는 뜻이 아닙니다."])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        day = sys.argv[1]
        report(day, dt.datetime.combine(dt.date.fromisoformat(day), dt.time(9, 5)))
    else:
        report()
