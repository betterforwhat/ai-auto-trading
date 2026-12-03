# PART 1 · 투자를 위한 Python 최소 기본기

Claude 앱을 설치하고, Claude 에게 시켜 Python 환경을 만들고, 삼성전자 1년치 주가를 받아 차트와 수익률을 계산합니다. 끝나면 내 컴퓨터에 주가 표, 가격 차트, 수익률 계산기 세 가지가 남습니다.

> 모든 실습은 모의 환경에서 합니다. 이 시간에는 주문이 없고 키도 쓰지 않습니다. 화면의 숫자는 2025-10-01 ~ 2026-10-02 의 지난 주가로 계산한 것이고 앞날의 수익을 보장하지 않습니다. 종목은 연습용 예시입니다.

## 1. 이 PART 에서 쓰는 것

| 무엇 | 어디 |
|---|---|
| 강의안 | 수강 자료의 `PART1_1_강의안.pdf` (54쪽) |
| 붙여넣을 프롬프트 | [붙여넣을_프롬프트.txt](붙여넣을_프롬프트.txt). 아래 글과 같습니다 |
| 완성코드 | [완성코드/](완성코드/). 이 시간이 끝났을 때의 파일 |
| 시작폴더 | 없습니다. 빈 폴더 `my-investment` 를 새로 만들어 시작합니다 |

아래에서 "대화창"은 Claude 앱 Code 탭의 대화창, "터미널"은 Claude 앱 안의 터미널(화면 오른쪽 위 `>_` 단추)입니다. 괄호 안의 쪽 번호는 강의안의 쪽입니다.

| 걸음 | 하는 일 | 어디서 | 강의안 |
|---|---|---|---|
| 1 | 터미널을 열고 세 명령 쳐 보기 | 터미널 | 6 ~ 8쪽 |
| 2 | Claude 앱 설치, 폴더 열기 | Claude 앱 | 9 ~ 11쪽 |
| 3 | 설치 요청문 붙여넣기 | 대화창 | 12 ~ 13쪽 |
| 4 | 내 손으로 다섯 줄 확인 | 터미널 | 14 ~ 15쪽 |
| 5 | 좋은 요청으로 첫 차트 | 대화창 · 터미널 | 16 ~ 19쪽 |
| 6 | 읽을 수 있어야 할 Python 여섯 가지 | 터미널 | 20 ~ 33쪽 |
| 7 | 삼성전자 1년치로 표 · 판단 · 차트 · 수익률 | 터미널 | 34 ~ 41쪽 |
| 8 | 첫 API, 환율 한 번 물어보기 | 터미널 | 42 ~ 46쪽 |
| 9 | 오류가 났을 때 | 대화창 | 47 ~ 52쪽 |

---

## 걸음 1 · 터미널을 열고 세 명령 (터미널)

맥은 `Command ⌘ + Space` 를 누르고 "터미널"을 칩니다. 윈도우는 시작 단추를 누르고 "powershell"을 칩니다. 관리자 권한으로 열지 않습니다.

맥:

```bash
pwd
ls
cd Desktop
pwd
```

윈도우:

```powershell
pwd
dir
cd Desktop
pwd
```

**내 화면에 나와야 하는 것**: `pwd` 는 지금 있는 폴더(맥 `/Users/내이름`, 윈도우 `C:\Users\내이름`), `ls` · `dir` 은 그 폴더에 든 것, `cd Desktop` 뒤의 `pwd` 는 끝에 `Desktop` 이 붙은 경로입니다.

## 걸음 2 · Claude 앱 설치, 폴더 열기 (Claude 앱)

사람이 설치하는 것은 Claude 앱 하나입니다. 나머지는 Claude 가 설치합니다.

| 차례 | 하는 일 |
|---|---|
| 1 | `claude.com/download` 에서 받아 설치합니다 |
| 2 | 내 계정으로 로그인합니다. 강의안은 Pro 구독 계정을 씁니다 |
| 3 | 위쪽 가운데의 **Code** 탭을 누릅니다 |
| 4 | 바탕화면에 `my-investment` 폴더를 새로 만들어 엽니다. 이름은 영문 소문자로, 빈칸 없이 씁니다 |
| 5 | 권한 모드는 Auto, 환경은 Local 로 둡니다 |

Node.js, Git, 터미널용 CLI 는 설치하지 않습니다.

## 걸음 3 · 설치 요청문 (대화창)

맥과 윈도우의 요청문이 같습니다. 그대로 붙여넣습니다. 중간에 실행해도 되는지 물으면 허용합니다.

```text
이 폴더(my-investment)에 Python 개발 환경을 만들어 줘.

1. uv 를 설치해 줘. (Mac: curl -LsSf https://astral.sh/uv/install.sh | sh / Windows: irm https://astral.sh/uv/install.ps1 | iex)
2. uv 로 Python 3.14 를 설치해 줘. 관리자 권한은 쓰지 마.
3. 이 폴더에 .venv 가상환경을 Python 3.14 로 만들어 줘.
4. 가상환경에 pandas, matplotlib, finance-datareader, requests 를 설치해 줘.
5. hello.py 파일을 만들어 줘. 실행하면 "투자 시스템 준비 완료" 를 출력하면 돼.
6. 다 끝나면 가상환경의 python 으로 다음을 실행해서 결과를 그대로 보여 줘.
   - python --version
   - python -c "import pandas; print(pandas.__version__)"
   - python hello.py
7. 마지막으로, 내가 터미널에서 가상환경을 켜는 명령을
   내 운영체제 기준으로 한 줄 알려 줘.
```

**내 화면에 나와야 하는 것**: 글자가 줄줄이 올라가다가 `Installed Python 3.14.x`, `Creating virtual environment at: .venv`, 마지막에 `투자 시스템 준비 완료` 가 보입니다. 폴더에 `.venv` 와 `hello.py` 가 생깁니다. 강의안의 실행(2026-10-05, 맥)은 전체 2분 안팎이었습니다.

## 걸음 4 · 내 손으로 다섯 줄 (터미널)

Claude 의 말만 믿지 않고 앱 안의 터미널에서 직접 확인합니다. 터미널은 화면 오른쪽 위의 `>_` 단추로 엽니다. 이미 `my-investment` 폴더 안이라 `cd` 는 필요 없습니다.

맥:

```bash
source .venv/bin/activate
python --version
python -c "import pandas; print(pandas.__version__)"
python hello.py
ls
```

윈도우:

```powershell
.venv\Scripts\Activate.ps1
python --version
python -c "import pandas; print(pandas.__version__)"
python hello.py
dir
```

**내 화면에 나와야 하는 것**: 줄 맨 앞에 `(.venv)` 가 붙고, 아래 세 줄이 나옵니다.

```text
Python 3.14.8
3.0.6
투자 시스템 준비 완료
```

버전의 끝자리는 설치한 날에 따라 다릅니다. `Python 3.14` 로 시작하고 pandas 버전 한 줄이 나오면 됩니다. 2026-12-04 에 새로 설치했을 때는 pandas 가 `3.1.2` 였습니다.

**다르게 나오면**: 윈도우에서 "스크립트를 실행할 수 없습니다"가 나오면 [막히면](#막히면) 표의 `Set-ExecutionPolicy` 한 줄을 먼저 칩니다.

## 걸음 5 · 좋은 요청으로 첫 차트 (대화창 · 터미널)

요청에는 다섯 칸이 있습니다. Goal(무엇을 원하나) · Context(지금 상황) · Constraint(지키거나 피할 것) · Output(결과 형태) · Test(확인 방법). 다 못 채워도 Goal 과 Test 두 칸만 있으면 결과가 달라집니다.

"삼성전자 주가 차트 그려줘"는 기간도, 저장할 곳도, 확인할 기준도 없습니다. 아래처럼 보냅니다.

```text
my-investment 폴더에 chart.py 를 만들어 줘.
FinanceDataReader 로 삼성전자(005930) 2025-10-01 부터 2026-10-02 까지 일별 데이터를 받아
종가(Close) 선 차트를 samsung_close.png 로 저장해 줘. 다른 라이브러리는 추가하지 말고,
실행한 뒤 데이터 행 수와 첫·마지막 날짜를 출력해서 보여 줘.
```

만든 뒤에는 터미널에서 내 손으로 한 번 더 돌립니다.

```bash
python chart.py
```

**내 화면에 나와야 하는 것**: 243행, 첫날 2025-10-01, 마지막 2026-10-02. 폴더에 `samsung_close.png` 가 생깁니다. Claude 가 만든 코드가 영상과 달라도 이 세 숫자가 같으면 맞는 코드입니다.

![삼성전자 종가 차트. 2026-12-04 에 완성코드의 chart.py 를 실제로 돌려 만든 그림](img/samsung_close.png)

---

## 걸음 6 · 읽을 수 있어야 할 Python 여섯 가지 (터미널)

변수, List, Dict, if, for, 함수입니다. 외우지 않고 한 줄씩 읽고 돌려 봅니다.

강의안 화면은 식 한 줄 아래에 결과 한 줄을 보여 줍니다. 파일로 저장해 `python 파일이름.py` 로 돌릴 때는 결과를 보고 싶은 줄을 `print( )` 로 감싸야 화면에 나옵니다. 아래 상자는 그렇게 감싼 판이고, [완성코드/개념연습/](완성코드/개념연습/) 에 같은 파일이 있습니다. 결과는 2026-12-04 에 실제로 돌린 것이고 강의안의 값과 같습니다.

### 6-1. 변수 (22 ~ 23쪽)

숫자만 적으면 계산은 되지만 무슨 계산인지 알 수 없습니다. 이름표를 붙입니다.

```python
samsung_price = 276000
samsung_qty   = 10
hynix_price   = 1842000
hynix_qty     = 2

total = (samsung_price * samsung_qty
         + hynix_price * hynix_qty)
print(total)
```

```text
6444000
```

`variables.py`:

```python
name  = "삼성전자"      # 글자 (문자열)
code  = "005930"         # 숫자처럼 보여도 글자
price = 276000           # 숫자 (정수)
rate  = 0.0055           # 숫자 (소수)
```

### 6-2. List · 자리 번호로 꺼내기 (24 ~ 25쪽)

`list_1.py`:

```python
# 최근 5거래일 삼성전자 종가 (2026-09-28 ~ 10-02)
closes = [270000, 275000, 269500, 274500, 276000]
#  자리:     0         1         2         3         4
#  뒤에서: -5        -4        -3        -2        -1

print(closes[0])       # 첫 번째 (5거래일 전)
print(closes[-1])      # 마지막 (오늘)
print(closes[-2])      # 어제
print(len(closes))     # 몇 개 들어 있나
```

```text
270000
276000
274500
5
```

`list_2.py`:

```python
closes = [270000, 275000, 269500, 274500, 276000]

print(closes[1:3])       # 자리 1부터 3 직전까지 → 자리 1, 2
print(closes[-3:])       # 뒤에서 3개 (최근 3일)
print(closes[:2])        # 앞에서 2개

print(max(closes))       # 가장 높은 값
print(sum(closes) / len(closes))     # 평균 = 합계 ÷ 개수
```

```text
[275000, 269500]
[269500, 274500, 276000]
[270000, 275000]
276000
273000.0
```

### 6-3. Dict · 이름표로 꺼내기 (26쪽)

`dict.py`:

```python
prices = {
    "삼성전자":   276000,
    "SK하이닉스": 1842000,
    "현대차":     347000,
}

print(prices["SK하이닉스"])     # 이름표로 꺼내기
prices["삼성전자"] = 277000     # 값 바꾸기
prices["NAVER"] = 215000        # 없던 이름표면 새로 추가
print(prices)

# 마지막 줄은 일부러 내는 오류입니다. 없는 이름표를 부르면 KeyError 가 납니다.
print(prices["카카오"])
```

```text
1842000
{'삼성전자': 277000, 'SK하이닉스': 1842000, '현대차': 347000, 'NAVER': 215000}
Traceback (most recent call last):
  ...
KeyError: '카카오'
```

마지막의 `KeyError` 는 고장이 아닙니다. 없는 이름표를 부르면 이렇게 알려 준다는 것을 보는 줄입니다.

### 6-4. if · 조건이 맞을 때만 (27쪽)

`if.py`:

```python
price  = 276000
target = 250000          # 이 가격 이상이면 사기로 했다

if price >= target:
    print("매수")          # 조건이 맞을 때만 실행 (공백 4칸)
else:
    print("대기")          # 아니면 이쪽

# 조건을 여러 개 이어 붙일 수도 있습니다
if price >= target and price < 300000:
    print("매수 · 아직 안 비쌈")
```

```text
매수
매수 · 아직 안 비쌈
```

강의안 화면에는 `>=` 가 `⩾` 한 글자처럼 보입니다. 글꼴이 두 글자를 붙여 그린 것이고, 칠 때는 `>` 와 `=` 두 글자입니다.

### 6-5. for · 같은 판단을 되풀이 (28 ~ 29쪽)

`for.py`:

```python
prices  = {"삼성전자": 276000, "SK하이닉스": 1842000, "현대차": 347000}
targets = {"삼성전자": 250000, "SK하이닉스": 2000000, "현대차": 300000}

for name in prices:              # 이름표를 하나씩 꺼내서
    price  = prices[name]
    target = targets[name]
    if price >= target:          # 종목마다 같은 판단
        print(name, "매수")
    else:
        print(name, "대기")
```

```text
삼성전자 매수
SK하이닉스 대기
현대차 매수
```

`for_list_dict.py`:

```python
# List 를 돌리면 → 값이 하나씩
codes = ["005930", "000660", "005380"]
for code in codes:
    print(code)

# Dict 를 돌리면 → 이름표(키)가 하나씩
prices = {"삼성전자": 276000, "SK하이닉스": 1842000}
for name in prices:
    print(name, prices[name])        # 값은 이름표로 꺼냄

# 이름표와 값을 한 번에 받기 → .items()
for name, price in prices.items():
    print(name, price)
```

```text
005930
000660
005380
삼성전자 276000
SK하이닉스 1842000
삼성전자 276000
SK하이닉스 1842000
```

### 6-6. 함수 · 넣으면 나오는 상자 (30 ~ 31쪽)

`function.py`:

```python
def moving_average(prices, n):      # 이름(입력1, 입력2):
    recent = prices[-n:]                # 뒤에서 n개
    return sum(recent) / n            # 결과 내보내기

closes = [270000, 275000, 269500, 274500, 276000]

print(moving_average(closes, 5))    # 부르기 = 상자에 넣기

ma5 = moving_average(closes, 5)     # 결과를 변수에 담기
if closes[-1] > ma5:
    print("평균 위")
```

```text
273000.0
평균 위
```

### 6-7. 라이브러리 · 남이 만든 함수 (32 ~ 33쪽)

주가를 받는 함수는 이미 누가 만들어 두었습니다. 여기서부터는 인터넷 연결이 필요합니다.

`library.py`:

```python
import FinanceDataReader as fdr     # 가져와서 fdr 이라고 부르겠다

# fdr 안에 DataReader 라는 함수가 들어 있습니다
# 입력: 종목코드, 시작일, 끝일 → 출력: 가격표
df = fdr.DataReader("005930", "2026-09-28", "2026-10-02")

# 쓰기 전에 확인: 끝 날짜(10-02)가 포함되나?
print(len(df))
print(df.index[-1])
```

```text
5
2026-10-02 00:00:00
```

5행이고 마지막이 10-02 이므로 끝 날짜가 포함됩니다. 이런 것은 Claude 에게 물어도 됩니다.

```text
이 함수가 끝 날짜를 포함하는지 확인해 줘
```

안에 무슨 함수가 있는지는 `dir(fdr)` 과 `help(fdr.DataReader)` 로 봅니다([완성코드/개념연습/find_functions.py](완성코드/개념연습/find_functions.py)). 쓰는 법을 물을 때는 기준을 같이 적습니다.

```text
FinanceDataReader 로 코스피 지수 받는 법을 README 기준으로 알려 줘
```

---

## 걸음 7 · 삼성전자 1년치로 표 · 판단 · 차트 · 수익률 (터미널)

여기부터의 파일은 [완성코드/](완성코드/) 에 그대로 있습니다. 한 파일씩 `python 파일이름.py` 로 돌립니다.

### 7-1. 1년치 주가를 표로 (36쪽)

`load_price.py`:

```python
import FinanceDataReader as fdr

df = fdr.DataReader("005930",            # 종목코드
                    "2025-10-01",         # 시작일
                    "2026-10-02")         # 끝일

print(df.shape)       # (행 수, 열 수)
print(df.head())      # 앞 5행
print(df.tail(3))     # 뒤 3행
```

```text
(243, 6)
             Open   High    Low  Close    Volume    Change
Date                                                      
2025-10-01  84900  86200  84700  86000  22039361  0.025030
2025-10-02  89300  90300  88700  89000  49883028  0.034884
2025-10-10  94000  94500  92700  94400  35269748  0.060674
2025-10-13  91300  93400  90700  93300  23883308 -0.011653
2025-10-14  95300  96000  90200  91600  35545235 -0.018221
              Open    High     Low   Close    Volume    Change
Date                                                          
2026-09-30  274500  276000  267500  269500  16477580 -0.020000
2026-10-01  266500  276000  264500  274500  13741073  0.018553
2026-10-02  273500  277000  271500  276000  11501250  0.005464
```

**내 화면에 나와야 하는 것**: 243행 6열, 첫 종가 86,000, 마지막 종가 276,000. 열 이름은 `Close`, `High` 처럼 대문자로 시작합니다.

### 7-2. 표에서 꺼내기 (37쪽)

`iloc_loc.py` ([완성코드/개념연습/](완성코드/개념연습/)):

```python
import FinanceDataReader as fdr

df = fdr.DataReader("005930", "2025-10-01", "2026-10-02")

# 번호로 꺼내기 · iloc  (List 와 같은 규칙)
print(df["Close"].iloc[-1])          # 마지막 줄 = 오늘 종가
print(df["Close"].iloc[-5:])         # 뒤에서 5줄 = 최근 5일
print(df.iloc[-1])                   # 열을 안 고르면 마지막 줄 전체

# 이름표(날짜)로 꺼내기 · loc  (Dict 와 같은 규칙)
print(df.loc["2026-06-18", "Close"])   # 그날의 종가
print(df.index[-1])                  # 마지막 줄의 이름표 = 마지막 날짜
```

```text
276000
Date
2026-09-28    270000
2026-09-29    275000
2026-09-30    269500
2026-10-01    274500
2026-10-02    276000
Name: Close, dtype: int64
Open      2.735000e+05
High      2.770000e+05
Low       2.715000e+05
Close     2.760000e+05
Volume    1.150125e+07
Change    5.464481e-03
Name: 2026-10-02 00:00:00, dtype: float64
362500
2026-10-02 00:00:00
```

가운데 묶음의 `2.735000e+05` 는 273,500 을 뜻합니다. 한 줄에 정수와 소수가 섞이면 pandas 가 이렇게 적습니다. 362,500 은 1년 중 종가가 가장 높았던 2026-06-18 의 값입니다. 강의안 화면에는 맨 위의 `import` 줄이 빠져 있어서 여기에는 넣었습니다.

### 7-3. 20일 고가 돌파 판단 (38쪽)

`breakout_check.py`:

```python
import FinanceDataReader as fdr
df = fdr.DataReader("005930", "2025-10-01", "2026-10-02")
today  = df["Close"].iloc[-1]
recent = df["High"].iloc[-21:-1]
high20 = max(recent)
if today > high20:
    signal = "매수 신호"
else:
    signal = "대기"
print(f"현재가 {today:,} / 20일 최고가 {high20:,} → {signal}")
```

```text
현재가 276,000 / 20일 최고가 286,500 → 대기
```

`iloc[-21:-1]` 은 오늘을 뺀 직전 20거래일입니다. 강의안 화면 왼쪽의 1 ~ 10 은 줄 번호이고 치지 않습니다.

### 7-4. 여러 종목에 같은 판단 (39쪽)

`breakout_many.py`:

```python
import FinanceDataReader as fdr

watchlist = ["005930", "000660", "005380"]      # 삼성전자, SK하이닉스, 현대차

for code in watchlist:                          # 하나씩 꺼내서
    df = fdr.DataReader(code, "2025-10-01", "2026-10-02")
    today  = df["Close"].iloc[-1]
    high20 = max(df["High"].iloc[-21:-1])
    if today > high20:
        print(code, "매수 신호", today)
    else:
        print(code, "대기", today, "/", high20)
```

```text
005930 대기 276000 / 286500
000660 대기 1842000 / 1935000
005380 대기 347000 / 395000
```

세 종목 모두 "대기"입니다. 강의안 화면은 아래가 잘려 둘째 줄까지만 보입니다. 셋째 줄은 2026-12-04 에 돌려 확인한 값입니다.

### 7-5. 차트 (40쪽)

`chart.py`:

```python
import FinanceDataReader as fdr
import matplotlib.pyplot as plt   # 차트 라이브러리

df = fdr.DataReader("005930",
                    "2025-10-01",
                    "2026-10-02")

df["Close"].plot(figsize=(12, 5))   # 종가 열을 선으로
plt.savefig("samsung_close.png")     # 파일로 저장

# 실행 후 폴더에 PNG 가 생깁니다
print(f"저장 완료: samsung_close.png ({len(df)}행)")
```

```text
저장 완료: samsung_close.png (243행)
```

같은 1년 안에 86,000원 → 362,500원 → 276,000원으로 움직였습니다. 마지막 `print` 한 줄은 강의안 16쪽의 터미널 화면에 보이는 줄이고, 40쪽의 코드에는 없어서 완성코드에 붙였습니다. 40쪽 화면에서 오른쪽이 잘린 주석 세 개는 뜻이 통하게 채웠습니다.

### 7-6. 수익률과 최대 낙폭 (41쪽)

`return_calc.py`:

```python
import FinanceDataReader as fdr
df = fdr.DataReader("005930", "2025-10-01", "2026-10-02")
close = df["Close"]                     # 종가 열
first = close.iloc[0]                   # 1년 전 종가
last  = close.iloc[-1]                  # 오늘 종가
ret   = (last / first - 1) * 100        # 수익률(%)

peak = close.cummax()                    # 그날까지의 최고 종가 (pandas 함수)
drawdown = (close / peak - 1) * 100     # 고점 대비 몇 % 빠졌나
mdd = drawdown.min()                     # 가장 많이 빠진 날

print(f"{first:,}원 → {last:,}원  수익률 {ret:.1f}%")
print(f"최대 낙폭 {mdd:.1f}%")
```

```text
86,000원 → 276,000원  수익률 220.9%
최대 낙폭 -42.9%
```

**내 화면에 나와야 하는 것**: 수익률 220.9%, 최대 낙폭 -42.9%. 1년 수익률 하나만 보면 중간에 고점(362,500원)에서 42.9% 빠진 구간이 보이지 않습니다.

---

## 걸음 8 · 첫 API, 환율 한 번 물어보기 (터미널)

키가 필요 없는 공개 API 에 요청을 보내고, 돌아온 JSON 에서 값을 꺼냅니다.

`fx.py`:

```python
import requests                         # 인터넷에 요청 보내는 라이브러리

url  = "https://api.frankfurter.dev/v1/latest?base=USD&symbols=KRW"
resp = requests.get(url)                # 서버에 부탁
data = resp.json()                      # 응답(JSON) → Dict 로
print(data)

krw = data["rates"]["KRW"]              # 이름표로 두 번 들어가기
print(f"1달러 = {krw}원")
```

강의안의 결과(2026-10-02 기준):

```text
{'amount': 1.0, 'base': 'USD', 'date': '2026-10-02',
 'rates': {'KRW': 1348.28}}
1달러 = 1348.28원
```

**내 화면에 나와야 하는 것**: 같은 모양의 두 줄. 날짜와 환율은 돌리는 날에 따라 다릅니다. 2026-12-04 에 돌렸을 때는 `'date': '2026-12-03'`, `1달러 = 1321.5원` 이었습니다. 주말에는 직전 영업일 값이 나옵니다.

더 해 보기: 주소 끝의 `KRW` 를 `EUR` 이나 `JPY` 로 바꾸고, 꺼내는 이름표도 같이 바꿔 다시 돌립니다.

---

## 걸음 9 · 오류가 났을 때 (대화창)

빨간 글씨가 뜨면 닫지 않고 마지막 줄부터 읽습니다. 그리고 "안 돼요" 대신 빨간 글씨를 `Traceback` 부터 마지막 줄까지 통째로 붙입니다. 아래는 강의안의 예문입니다. `Traceback` 아래는 내 터미널에 뜬 글로 바꿉니다.

```text
python breakout_check.py 를 실행했더니 아래 오류가 납니다.

Traceback (most recent call last):
  File "breakout_check.py", line 4, in <module>
    recent = df["high"].iloc[-21:-1]
KeyError: 'high'
```

같은 코드가 내 컴퓨터에서만 안 될 때는 내 상황을 같이 적습니다. 칸마다 내 것으로 바꿉니다.

```text
[무엇을] my-investment 폴더에서 python breakout_check.py 를 실행했습니다.
[언제부터] 영상 따라서 열 이름을 "high" 로 바꾼 뒤부터 납니다.
[오류] Traceback (most recent call last):
          File "breakout_check.py", line 4, in <module>
            recent = df["high"].iloc[-21:-1]
        KeyError: 'high'
[환경] Mac · Python 3.14 · (.venv) 켜져 있음 · FinanceDataReader 0.9.202
[확인한 것] print(df.columns) 를 찍어 보니
          ['Open', 'High', 'Low', 'Close', 'Volume', 'Change'] 입니다.

원인을 설명하고 고쳐 주세요.
```

Claude 가 고쳤다고 해도 내 손으로 다시 돌려 숫자(243행, 276,000 처럼 아는 값)를 확인합니다. 그리고 한 번 더 묻습니다.

```text
뭘 고쳤고 왜 그게 원인이었는지 두 줄로 설명해 줘.
```

## 막히면

| 화면에 보이는 글자 | 뜻 | 지금 할 일 |
|---|---|---|
| 윈도우에서 `python` 을 쳤는데 Microsoft Store 가 열린다 | 가상환경이 꺼져 있습니다 | `.venv\Scripts\Activate.ps1` 을 먼저 치고 다시 |
| `zsh: command not found: python` (맥) | 가상환경이 꺼져 있습니다 | `source .venv/bin/activate` 를 먼저 치고 다시 |
| `이 시스템에서 스크립트를 실행할 수 없으므로…` (윈도우) | PowerShell 보안 설정. 처음 한 번만 | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` 를 치고 다시 Activate |
| `ModuleNotFoundError: No module named 'FinanceDataReader'` | `(.venv)` 가 안 켜졌거나 설치가 안 됐습니다 | 줄 앞의 `(.venv)` 를 확인. 그래도 나면 대화창에 `finance-datareader 설치해 줘` |
| `FileNotFoundError: … 'hello.py'` | 다른 폴더에서 실행했습니다 | `pwd` 로 위치를 보고 `cd` 로 `my-investment` 폴더로 |
| `KeyError: 'high'` | 그런 열 이름이 없습니다 | `print(df.columns)` 로 진짜 이름을 봅니다(`High`, 대문자) |
| `IndentationError: unexpected indent` | 들여쓰기 칸 수가 어긋났습니다 | 대화창에 `들여쓰기 고쳐 줘`. `if` · `for` 아래는 빈칸 4칸 |

터미널을 새로 열 때마다 가상환경을 켜는 한 줄을 먼저 칩니다. 이 두 줄이 질문의 절반입니다. 표에 없는 오류는 걸음 9 의 틀로 Claude 에게 묻습니다. 과정 전체의 막힘은 [부록 6 · 막혔을 때](../부록/06_막혔을_때.md) 에 모았습니다.

## 끝나면 내 폴더에 남는 것

```text
my-investment/
├── .venv/                # 가상환경 (건드리지 않음)
├── hello.py              # 첫 실행
├── load_price.py         # 삼성전자 1년치 → 표
├── breakout_check.py     # 20일 고가 돌파 판단 (if)
├── breakout_many.py      # 여러 종목 반복 판단 (for)
├── chart.py
├── samsung_close.png     # 차트
├── return_calc.py        # 수익률 · 최대 낙폭
└── fx.py                 # 첫 API 호출
```

강의안 53쪽의 목록에는 `samsung_1y.csv` (243행)도 있습니다. 강의안에 이 파일을 만드는 코드가 없어서 완성코드에는 넣지 않았습니다.

## 알아 둘 것

- 완성코드는 2026-12-04 에 Python 3.14.8, pandas 3.1.2, FinanceDataReader 0.9.202 로 전부 돌려 확인했습니다. 결과는 강의안과 같았습니다(환율만 날짜에 따라 다릅니다).
- 주가는 FinanceDataReader 가 인터넷에서 받아 옵니다. 같은 기간(2025-10-01 ~ 2026-10-02)을 받으면 같은 숫자가 나와야 하지만, 뒤에 주가가 수정(액면분할 등)되면 달라질 수 있습니다.
- Claude 앱의 화면과 단추 위치는 강의안을 찍은 때(2026-10-05)와 다를 수 있습니다.

다음은 [PART 2 · 금융데이터 가져오기](../PART2_금융데이터_가져오기/) 입니다.
