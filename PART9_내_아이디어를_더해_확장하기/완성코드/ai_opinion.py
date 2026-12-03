"""
ai_opinion: "AI 는 오늘 뭐라고 해?" — 종목마다 모델의 의견 한 줄. 주문은 하지 않는다. 승인 전에 같이 보는 참고 의견이다.

① 재료     고른 날짜보다 앞선 일봉만 (prices.sqlite). 그날 아침에는 그날의 일봉이 아직 없다 (plan.py 와 같다)
② 방법     predict.py 의 features(특징 여섯 개)와 로지스틱 회귀를 그대로 쓴다.
           predict.py 처럼 앞 70% 로 배우고 뒤 30% 로 시험한 뒤, 그 모델에게 가장 최근 일봉을 주고 "다음 거래일에 오를까"를 묻는다
③ 출력     예측(오른다 · 내린다) · 시험 정확도 · 기준선(시험 기간에 "무조건 오른다"고 답했을 때의 정확도)
           시험 정확도가 기준선보다 높지 않으면 "참고하지 않음"
④ 쓰는 곳  터미널: python ai_opinion.py 2026-09-28  ·  화면(app.py): opinions(날짜) 를 불러 쓴다
⑤ 검산     배운 기간의 마지막 날 < 시험 기간의 첫 날 · 의견에 쓴 일봉 < 고른 날짜 (내일을 미리 보지 않는다)

실행  python ai_opinion.py               오늘 날짜로
      python ai_opinion.py 2026-09-28    그날 아침이라고 치고
"""
from __future__ import annotations

import datetime as dt
import sys
import warnings

import pandas as pd

import predict as P
import rule as R

warnings.filterwarnings("ignore")


def opinion(g: pd.DataFrame) -> dict | None:
    """g = 한 종목의 일봉(고른 날짜 이전까지). 배울 일봉이 모자라면 None."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    g = g.reset_index(drop=True)
    f = P.features(g)                                        # predict.py 의 특징 여섯 개와 정답(다음 날 종가가 올랐는가)
    cut = int(len(f) * P.SPLIT)                              # predict.py 와 같은 자리(앞 70%)에서 자른다
    tr, te = f.iloc[:cut], f.iloc[cut:]
    if len(tr) < 60 or len(te) < 20:
        return None
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))     # predict.py 의 로지스틱 회귀와 같은 설정
    model.fit(tr[P.FEATURES].values, tr["y"].values)
    test_acc = float((model.predict(te[P.FEATURES].values) == te["y"].values).mean())
    always_up = float(te["y"].mean())                        # 기준선: 시험 기간에 실제로 오른 날의 비율

    # 가장 최근 일봉의 특징. P.features 는 정답을 아직 모르는 마지막 이틀을 버리므로, 마지막 줄을 두 번 덧붙여 그 날을 남긴다.
    # 특징 여섯 개는 그 날까지의 값만 쓰므로 덧붙인 줄의 영향을 받지 않는다.
    last = P.features(pd.concat([g, g.tail(1), g.tail(1)], ignore_index=True)).iloc[-1]
    up = bool(model.predict([last[P.FEATURES].values])[0] == 1)
    usable = test_acc > always_up
    word = "오른다" if up else "내린다"
    line = (f"{word} · 시험 정확도 {test_acc:.1%} {'>' if usable else '≤'} 기준선 {always_up:.1%} "
            f"→ {'참고함' if usable else '참고하지 않음'}")
    return {"date": str(last["date"]), "up": up, "word": word, "test_acc": test_acc, "always_up": always_up,
            "usable": usable, "line": line,
            "train": (tr["date"].min(), tr["date"].max(), len(tr)), "test": (te["date"].min(), te["date"].max(), len(te))}


def opinions(today: str) -> dict[str, dict | None]:
    """관심 종목 전부의 의견. {종목코드: 의견}"""
    prices = R.load_prices()
    seen = prices[prices["date"] < today]                    # 고른 날짜보다 앞선 일봉만
    return {code: opinion(seen[seen["symbol"] == code]) for code in R.load_watchlist()}


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    today = args[0] if args else dt.date.today().isoformat()
    names, ops = R.load_watchlist(), opinions(today)
    print(f"═══ ai_opinion · {today} 아침 · 다음 거래일에 오를까 · 참고 의견 (주문하지 않음)")
    ok = True
    for code, name in names.items():
        o = ops[code]
        if o is None:
            print(f"\n■ {name}({code})  일봉이 모자라 의견을 내지 않습니다.")
            continue
        print(f"\n■ {name}({code})  의견에 쓴 일봉 {o['date']}")
        print(f"  의견        {o['line']}")
        print(f"  배운 기간   {o['train'][0]} ~ {o['train'][1]} ({o['train'][2]}일)")
        print(f"  시험 기간   {o['test'][0]} ~ {o['test'][1]} ({o['test'][2]}일)")
        c1, c2 = o["train"][1] < o["test"][0], o["date"] < today
        ok = ok and c1 and c2
        print(f"  검산1 배운 기간 마지막 날 {o['train'][1]} < 시험 첫 날 {o['test'][0]} → {'OK' if c1 else 'FAIL'}")
        print(f"  검산2 의견에 쓴 일봉 {o['date']} < 고른 날짜 {today} → {'OK' if c2 else 'FAIL'}")
    use = sum(1 for o in ops.values() if o and o["usable"])
    print(f"\n■ 한눈에  참고할 수 있는 의견 {use}/{len(ops)} · 기준선을 넘지 못한 의견은 참고하지 않습니다.")
    print("RESULT:", "ALL OK" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
