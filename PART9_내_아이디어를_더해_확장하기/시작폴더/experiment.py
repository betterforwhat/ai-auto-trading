"""
experiment: "한 가지만 바꾸면 어떻게 달라지나?" — 한 번에 하나만 바꾸는 실험을 기록과 함께 돌린다.

실험 양식(실험기록_양식.md)의 다섯 칸을 그대로 따른다.
  ① 가설      왜 달라질 것으로 보는가            --hypothesis
  ② 바꾼 것   설정 하나 (값 한 개)               --set 이름=값
  ③ 예상      실행 전에 숫자·방향으로 적는다     --expect       ← 돌리기 전에 적는 칸
  ④ 결과      기준과 나란히 비교 (같은 기간·같은 비용·같은 검산)
  ⑤ 다음      다른 기간으로 확인, 다음 실험      --next

바꿀 수 있는 설정은 넷이다. 한 번에 하나만 받는다.
  entry_days     직전 며칠의 고가를 넘어야 사는가        (기준값 rule.py 의 RULE)
  stop_drop      산 뒤 최고 종가에서 몇 % 내려오면 파는가  (기준값 rule.py 의 RULE, 0.10 = 10%)
  slippage       체결가가 시가보다 불리해지는 폭          (기준값 settings.py 의 SLIPPAGE, 0.0005 = 0.05%)
  volume_confirm 거래량도 볼 것인가 (1 = 오늘 거래량 > 직전 평균일 때만 산다)  (기준값 rule.py 의 RULE, 0 = 꺼짐)

rule.py·settings.py 는 고치지 않는다. 바꾼 값은 이번 실행에서만 쓰고, 기준(바꾸기 전)도 같이 돌려 나란히 놓는다.
결과는 out/experiments.csv 에 한 줄씩 쌓인다(엑셀에서 열면 한글이 깨지지 않게 utf-8-sig).
모든 주문은 가상이다. 이 파일은 주문을 내지 않는다.

실행
  python experiment.py                                         기본 예시: 손절 폭 0.10 → 0.15
  python experiment.py --set entry_days=40 --hypothesis "..." --expect "..."
  python experiment.py --set stop_drop=0.15 --from 2025-06-30   뒤 기간에서만 비교 (기준도 같은 기간)
  python experiment.py --list                                   지금까지의 실험 기록 보기
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import sys

import backtest
import rule as R
import settings

CSV_PATH = settings.OUT / "experiments.csv"
COLUMNS = ["번호", "실행일시", "가설", "바꾼 것", "기준값", "바꾼 값", "예상", "결과",
           "기준 총수익률", "변경 총수익률", "기준 최대낙폭", "변경 최대낙폭", "기준 거래", "변경 거래", "검산", "다음"]

# 바꿀 수 있는 설정: 이름 → (설명, 기준값, 값의 범위, 값을 읽는 함수)
KNOBS = {
    "entry_days": ("돌파 기준일", lambda: R.RULE["entry_days"], (2, 250), int),
    "stop_drop": ("손절 폭", lambda: R.RULE["stop_drop"], (0.01, 0.50), float),
    "slippage": ("슬리피지", lambda: settings.SLIPPAGE, (0.0, 0.01), float),
    "volume_confirm": ("거래량 확인", lambda: R.RULE.get("volume_confirm", 0), (0, 1), int),
}

DEFAULT = {
    "set": "stop_drop=0.15",
    "hypothesis": "-10% 는 잠깐 흔들려도 팔리는 폭이다. 폭을 넓히면 팔았다가 더 비싸게 다시 사는 판이 줄 것이다.",
    "expect": "거래 횟수는 줄고, 최대 낙폭은 더 깊어진다.",
}


def parse_set(text: str) -> tuple[str, float]:
    """'이름=값' 한 개만 받는다. 둘 이상을 한꺼번에 바꾸려는 시도는 막는다."""
    if "," in text or text.count("=") != 1:
        raise SystemExit("한 번에 하나만 바꿉니다. --set 이름=값 형태로 한 개만 적으세요. 예) --set stop_drop=0.15")
    name, raw = (s.strip() for s in text.split("="))
    if name not in KNOBS:
        raise SystemExit(f"바꿀 수 있는 설정은 {', '.join(KNOBS)} 입니다. ({name!r} 은 없습니다)")
    label, _, (lo, hi), cast = KNOBS[name]
    try:
        value = cast(raw)
    except ValueError:
        raise SystemExit(f"{name} 의 값이 숫자가 아닙니다: {raw!r}")
    if not lo <= value <= hi:
        raise SystemExit(f"{name}({label}) 의 값은 {lo} ~ {hi} 사이여야 합니다: {value}")
    return name, value


def run_case(prices, names, rule: dict, slip: float | None, start: str | None):
    res = backtest.run(prices, names, rule, start=start, slip=slip)
    st = backtest.stats(res.equity["rule"], res.equity["date"], res.seed)
    hold = backtest.stats(res.equity["hold"], res.equity["date"], res.seed)
    checks = backtest.verify(res, prices, names, rule, start)
    return {"res": res, "total": st["total"], "mdd": st["mdd"], "hold": hold["total"], "trades": len(res.trades),
            "ok": all(ok for _, ok, _ in checks), "checks": checks}


def fmt_value(name: str, v: float) -> str:
    if name == "volume_confirm":
        return "켬" if v else "꺼짐"
    return f"{int(v)}일" if name == "entry_days" else f"{v:.2%}" if name == "slippage" else f"-{v:.0%}" if v >= 0.1 or v == 0 else f"-{v:.1%}"


def next_number() -> int:
    if not CSV_PATH.exists():
        return 1
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        return sum(1 for _ in csv.DictReader(f)) + 1


def show_list() -> int:
    if not CSV_PATH.exists():
        print("아직 실험 기록이 없습니다. python experiment.py 를 먼저 돌려 보세요.")
        return 0
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            print(f"#{r['번호']}  {r['실행일시']}  {r['바꾼 것']}: {r['기준값']} → {r['바꾼 값']}")
            print(f"     가설  {r['가설']}")
            print(f"     예상  {r['예상']}")
            print(f"     결과  {r['결과']}")
            if r["다음"]:
                print(f"     다음  {r['다음']}")
    return 0


def record(hypothesis: str, what: str, base_text: str, value_text: str, expect: str, base: dict, var: dict,
           period: str, next_step: str = "") -> dict:
    """실험 한 건을 out/experiments.csv 에 한 줄 더한다 (터미널의 experiment.py 와 화면의 '내 전략 만들기' 가 같이 쓴다)."""
    verdict = "OK" if base["ok"] and var["ok"] else "FAIL"
    summary = (f"총수익률 {base['total']:+.1%}→{var['total']:+.1%} · 최대낙폭 {base['mdd']:.1%}→{var['mdd']:.1%}"
               f" · 거래 {base['trades']}→{var['trades']}건 · {period}")
    row = {"번호": next_number(), "실행일시": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "가설": hypothesis,
           "바꾼 것": what, "기준값": base_text, "바꾼 값": value_text,
           "예상": expect, "결과": summary,
           "기준 총수익률": f"{base['total']:.4f}", "변경 총수익률": f"{var['total']:.4f}",
           "기준 최대낙폭": f"{base['mdd']:.4f}", "변경 최대낙폭": f"{var['mdd']:.4f}",
           "기준 거래": base["trades"], "변경 거래": var["trades"], "검산": verdict, "다음": next_step}
    new_file = not CSV_PATH.exists()
    with open(CSV_PATH, "a", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        if new_file:
            w.writeheader()
        w.writerow(row)
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description="한 번에 하나만 바꾸는 실험")
    ap.add_argument("--set", dest="change", help="바꿀 설정 하나. 이름=값 (entry_days · stop_drop · slippage · volume_confirm)")
    ap.add_argument("--hypothesis", help="가설: 왜 달라질 것으로 보는가")
    ap.add_argument("--expect", help="예상: 실행 전에 적는다 (거래 횟수·최대 낙폭 등)")
    ap.add_argument("--next", dest="next_step", default="", help="다음: 다른 기간으로 확인할지, 다음에 바꿀 것")
    ap.add_argument("--from", dest="start", help="이 날짜부터 매매 (기준과 변경 모두 같은 기간)")
    ap.add_argument("--list", action="store_true", help="지금까지의 실험 기록 보기")
    a = ap.parse_args()

    if a.list:
        return show_list()

    example = a.change is None
    change = a.change or DEFAULT["set"]
    hypothesis = a.hypothesis or (DEFAULT["hypothesis"] if example else None)
    expect = a.expect or (DEFAULT["expect"] if example else None)
    name, value = parse_set(change)
    if not example and not (hypothesis and expect):
        raise SystemExit("가설(--hypothesis)과 예상(--expect)을 먼저 적으세요. 예상은 결과를 보기 전에 적어야 의미가 있습니다.")
    label, base_of, _, _ = KNOBS[name]
    base_value = base_of()
    if value == base_value:
        raise SystemExit(f"{name} 의 기준값이 이미 {base_value} 입니다. 다른 값으로 바꿔 보세요.")

    prices, names = R.load_prices(), R.load_watchlist()
    period = f"{a.start} ~" if a.start else "전체 기간"
    print(f"═══ experiment · {label}({name}) {fmt_value(name, base_value)} → {fmt_value(name, value)} · {period} · 종목 {len(names)}개 · 가상 매매")
    if example:
        print("    (기본 예시입니다. 내 실험은 --set 이름=값 --hypothesis \"...\" --expect \"...\" 로 돌립니다)")
    print(f"\n■ 실험 양식\n  가설     {hypothesis}\n  바꾼 것  {label}({name}) 하나만: {fmt_value(name, base_value)} → {fmt_value(name, value)}\n  예상     {expect}")

    rule_b, rule_v = dict(R.RULE), dict(R.RULE)
    slip_b = slip_v = None
    if name == "slippage":
        slip_b, slip_v = settings.SLIPPAGE, value
    else:
        rule_v[name] = value
    base = run_case(prices, names, rule_b, slip_b, a.start)
    var = run_case(prices, names, rule_v, slip_v, a.start)

    d_total = (var["total"] - base["total"]) * 100
    print("\n■ 결과  (같은 종목 · 같은 기간 · 같은 비용 · 같은 검산)")
    print(f"  {backtest._pad('', 12)}{'기준':>14}{'바꾼 뒤':>14}{'차이':>12}")
    print(f"  {backtest._pad('총수익률', 12)}{base['total']:>+14.1%}{var['total']:>+14.1%}{d_total:>+10.1f}%p")
    print(f"  {backtest._pad('최대 낙폭', 12)}{base['mdd']:>14.1%}{var['mdd']:>14.1%}{(var['mdd'] - base['mdd']) * 100:>+10.1f}%p")
    print(f"  {backtest._pad('거래 횟수', 12)}{base['trades']:>14}{var['trades']:>14}{var['trades'] - base['trades']:>+11}건")
    print(f"  {backtest._pad('그냥 보유', 12)}{base['hold']:>+14.1%}{var['hold']:>+14.1%}   (참고: 규칙과 무관)")
    print("\n■ 검산")
    for tag, case in (("기준", base), ("바꾼 뒤", var)):
        for n, ok, detail in case["checks"]:
            print(f"  [{tag}] {backtest._pad(n, 52)} ... {'OK' if ok else 'FAIL'}  {detail}")

    row = record(hypothesis, f"{label}({name})", fmt_value(name, base_value), fmt_value(name, value), expect,
                 base, var, period, a.next_step)
    verdict = row["검산"]

    print("\n■ 읽는 법")
    print("  1) 검산이 전부 OK 인지 먼저 본다. FAIL 이면 아래 숫자는 읽지 않는다.")
    print("  2) 예상과 비교한다. 예상이 맞았나, 틀렸나. 틀렸다면 가설의 어느 부분이 틀렸나.")
    print("  3) 총수익률 하나로 고르지 않는다. 거래 횟수·최대 낙폭을 같이 본다.")
    print("  4) 한 기간의 결과일 뿐이다. 다른 기간에서도 같은지 --from 으로 확인하고, 기록의 '다음' 칸에 적는다.")
    print(f"\n저장  out/experiments.csv ({row['번호']}번째 줄) · 과거 성과는 미래 수익을 보장하지 않습니다.")
    print("RESULT:", "ALL OK" if verdict == "OK" else "FAIL")
    return 0 if verdict == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
