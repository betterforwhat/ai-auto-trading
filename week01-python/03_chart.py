"""
03_chart: 종가와 20일 이동평균을 PNG 로 그린다.

실행: python 03_chart.py [종목코드]      → out/chart_<종목코드>.png
"""
import sys
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")                                   # 화면 없이 파일로만 그린다
import matplotlib.pyplot as plt
from matplotlib import font_manager
import pandas as pd

HERE = Path(__file__).resolve().parent
NAMES = {"005930": "삼성전자", "000660": "SK하이닉스", "005380": "현대차"}

# 한글이 깨지면 이 줄의 글꼴 이름을 내 컴퓨터에 있는 것으로 바꾼다 (맥 AppleGothic · 윈도우 Malgun Gothic)
installed = {f.name for f in font_manager.fontManager.ttflist}
for name in ["AppleGothic", "Malgun Gothic", "NanumGothic"]:
    if name in installed:
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False
warnings.filterwarnings("ignore", message="Glyph .* missing")

code = sys.argv[1] if len(sys.argv) > 1 else "005930"
df = pd.read_csv(HERE / "data" / "prices.csv", dtype={"symbol": str})
df = df[df["symbol"] == code].sort_values("date").reset_index(drop=True)
if df.empty:
    sys.exit(f"{code} 종목이 data/prices.csv 에 없습니다.")

df["date"] = pd.to_datetime(df["date"])
df["ma20"] = df["close"].rolling(20).mean()

fig, ax = plt.subplots(figsize=(12, 5))
ax.plot(df["date"], df["close"], label="종가", linewidth=1.2)
ax.plot(df["date"], df["ma20"], label="20일 평균", linewidth=1.2)
hi = df.loc[df["close"].idxmax()]
ax.annotate(f"최고 {hi['close']:,.0f}원\n{hi['date']:%Y-%m-%d}", (hi["date"], hi["close"]),
            textcoords="offset points", xytext=(10, -30), arrowprops={"arrowstyle": "-"})
ax.set_title(f"{NAMES.get(code, code)} ({code}) 종가 · 교육용 예시 데이터")
ax.legend()
ax.grid(alpha=0.3)

out = HERE / "out"
out.mkdir(exist_ok=True)
path = out / f"chart_{code}.png"
fig.savefig(path, dpi=110, bbox_inches="tight")
print(f"그림을 저장했습니다: out/{path.name}  ({path.stat().st_size:,} bytes)")
print(f"처음 {df['close'].iloc[0]:,.0f}원 → 최고 {hi['close']:,.0f}원 → 마지막 {df['close'].iloc[-1]:,.0f}원")
