"""
predict: "내일 오를지, AI 는 맞힐 수 있어?" — 맞히는지보다, 맞혔다는 말을 어떻게 확인하는지 보는 실험.

① 재료     prices.sqlite · 종목마다 따로 학습
② 문제     오늘 종가까지의 숫자 여섯 개(특징)로 "내일 종가가 오늘보다 높은가"(정답)를 맞히기
           특징: 1일·5일·20일 수익률, 20일 변동성, 거래량이 20일 평균의 몇 배인가, 20일 최고가 대비 위치
③ 방법     앞 70% 기간으로 배우고, 뒤 30% 기간으로 시험 (시간 순서대로 자른다. 섞지 않는다)
           모델 둘: 로지스틱 회귀(단순), 랜덤 포레스트(복잡)
④ 보여주기 배운 기간 정확도 vs 시험 기간 정확도 · "무조건 오른다" 찍기와 비교 · 예측대로 사고판 결과(비용 포함) vs 그냥 보유
⑤ 검산     배운 기간의 마지막 날 < 시험 기간의 첫 날 · 정답을 뒤섞어 가르치면 시험 정확도가 찍기 수준으로 떨어지는가

실행  python predict.py          기본 실험
      python predict.py --leak   일부러 실수 하나를 넣는다: 특징에 '내일'이 한 방울 섞이면 어떻게 보이나
"""
from __future__ import annotations

import sys
import warnings

import numpy as np
import pandas as pd

import cost
import rule as R
import settings
from backtest import _pad

warnings.filterwarnings("ignore")
FEATURES = ["ret1", "ret5", "ret20", "vol20", "volx", "pos20"]
SPLIT = 0.7


def features(g: pd.DataFrame, leak: bool = False) -> pd.DataFrame:
    g = g.reset_index(drop=True).copy()
    c = g["close"]
    g["ret1"], g["ret5"], g["ret20"] = c.pct_change(1), c.pct_change(5), c.pct_change(20)
    g["vol20"] = c.pct_change().rolling(20).std()
    g["volx"] = g["volume"] / g["volume"].rolling(20).mean()
    g["pos20"] = c / g["high"].rolling(20).max() - 1
    if leak:                                             # 흔한 실수: 가운데 정렬 평균 — 오늘 값에 내일·모레 종가가 섞인다
        g["pos20"] = c.rolling(5, center=True).mean() / c - 1
    g["y"] = (c.shift(-1) > c).astype(int)               # 정답: 내일 종가가 오늘보다 높은가
    g["next_open"], g["next2_open"] = g["open"].shift(-1), g["open"].shift(-2)
    return g.dropna(subset=FEATURES + ["next2_open"]).reset_index(drop=True)


def trade(test: pd.DataFrame, pred: np.ndarray) -> tuple[float, float, int]:
    """예측이 '오른다'면 다음 날 시가에 사서 그다음 날 시가에 판다(연속이면 들고 간다). 비용 포함. (예측 매매, 그냥 보유, 거래 횟수)"""
    cash, qty, n = 1.0, 0.0, 0
    for i in range(len(test)):
        o = test["next_open"].iloc[i]
        if pred[i] == 1 and qty == 0:
            px = cost.fill_price("BUY", o); qty = cash / (px * (1 + settings.FEE_RATE)); cash = 0.0; n += 1
        elif pred[i] == 0 and qty > 0:
            px = cost.fill_price("SELL", o); cash = qty * px * (1 - settings.FEE_RATE - settings.SELL_TAX_RATE); qty = 0.0; n += 1
    last = test["next2_open"].iloc[-1]
    final = cash + qty * last
    b0 = cost.fill_price("BUY", test["next_open"].iloc[0])
    hold = last / (b0 * (1 + settings.FEE_RATE))
    return final - 1, hold - 1, n


def experiment(g: pd.DataFrame, leak: bool = False, seed: int = 0) -> dict:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    f = features(g, leak)
    cut = int(len(f) * SPLIT)
    tr, te = f.iloc[:cut], f.iloc[cut:].reset_index(drop=True)
    Xtr, ytr, Xte, yte = tr[FEATURES].values, tr["y"].values, te[FEATURES].values, te["y"].values
    models = {"로지스틱 회귀": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
              "랜덤 포레스트": RandomForestClassifier(n_estimators=300, random_state=seed)}
    out = {"train": (tr["date"].min(), tr["date"].max(), len(tr)), "test": (te["date"].min(), te["date"].max(), len(te)),   # 가장 이른 날 ~ 가장 늦은 날
           "always_up": float(yte.mean()), "models": {}}
    for name, m in models.items():
        m.fit(Xtr, ytr)
        pred = m.predict(Xte)
        strat, hold, n = trade(te, pred)
        out["models"][name] = {"train_acc": float(m.score(Xtr, ytr)), "test_acc": float((pred == yte).mean()),
                               "strategy": strat, "hold": hold, "trades": n}
    rng = np.random.default_rng(seed)                     # 검산: 정답을 뒤섞어 가르친다 → 배울 게 없어야 정상
    accs = []
    for _ in range(5):
        m = RandomForestClassifier(n_estimators=100, random_state=seed).fit(Xtr, rng.permutation(ytr))
        accs.append(float((m.predict(Xte) == yte).mean()))
    out["shuffled_acc"] = float(np.mean(accs))
    return out


def main() -> int:
    leak = "--leak" in sys.argv
    prices, names = R.load_prices(), R.load_watchlist()
    print(f"═══ predict · 내일 종가가 오늘보다 높은가 · 앞 {SPLIT:.0%} 로 배우고 뒤 {1 - SPLIT:.0%} 로 시험"
          + (" · 일부러 '내일'을 섞은 실수 버전" if leak else ""))
    rows, ok_all = [], True
    for code, name in names.items():
        r = experiment(prices[prices["symbol"] == code], leak)
        print(f"\n■ {name}({code})  배운 기간 {r['train'][0]} ~ {r['train'][1]} ({r['train'][2]}일)"
              f" · 시험 기간 {r['test'][0]} ~ {r['test'][1]} ({r['test'][2]}일)")
        print(f"  {_pad('', 18)}{'배운 기간':>8}{'시험 기간':>8}{'예측대로 매매':>10}{'그냥 보유':>8}{'거래':>6}")
        for m, v in r["models"].items():
            print(f"  {_pad(m, 18)}{v['train_acc']:>12.1%}{v['test_acc']:>12.1%}{v['strategy']:>+15.1%}{v['hold']:>+12.1%}{v['trades']:>7}")
            rows.append({"symbol": code, "name": name, "model": m, **v, "always_up": r["always_up"], "leak": leak})
        print(f"  {_pad('무조건 오른다', 18)}{'':>12}{r['always_up']:>12.1%}   ← 이것보다 높아야 '맞힌다'고 말할 수 있다")
        c1 = r["train"][1] < r["test"][0]
        c2 = abs(r["shuffled_acc"] - 0.5) < 0.08
        ok_all &= c1 and (c2 or leak)
        print(f"  검산1 배운 기간 마지막 날 {r['train'][1]} < 시험 첫 날 {r['test'][0]} → {'OK' if c1 else 'FAIL'}")
        print(f"  검산2 정답을 뒤섞어 가르치면 시험 정확도 {r['shuffled_acc']:.1%} (찍기 수준 50% 근처여야 함) → {'OK' if c2 else 'FAIL'}")

    df = pd.DataFrame(rows)
    df.round(4).to_csv(settings.OUT / ("predict_leak.csv" if leak else "predict.csv"), index=False)
    best = df.loc[df["test_acc"].idxmax()]
    beat = int((df["test_acc"] > df["always_up"]).sum())
    won = int((df["strategy"] > df["hold"]).sum())
    print(f"\n■ 한눈에  시험 정확도 {df['test_acc'].min():.1%} ~ {df['test_acc'].max():.1%}"
          f" · '무조건 오른다'를 이긴 경우 {beat}/{len(df)} · 비용 넣고 그냥 보유를 이긴 경우 {won}/{len(df)}")
    print(f"  배운 기간에서는 {df['train_acc'].max():.0%} 까지 맞혔다. 이미 본 문제를 다시 푼 점수다.")
    if leak:
        print("  시험 정확도가 갑자기 높아졌다면 실력이 아니라 누수다. 특징 한 칸에 내일·모레 종가가 섞여 있었다.")
    print(f"\n저장  out/{'predict_leak.csv' if leak else 'predict.csv'}")
    print("RESULT:", "ALL OK" if ok_all else "FAIL")
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
