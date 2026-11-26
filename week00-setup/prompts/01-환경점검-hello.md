# hello.py 를 실행해서 환경이 준비됐는지 보고, FAIL 이 있으면 원인을 풀어 쓰게 한다
언제 쓰나: 0주차 README 걸음 3 (Claude Code 에 처음 말을 건다)

## 치는 말
```text
이 폴더의 week00-setup/hello.py 를 실행해서 결과를 보여 줘.
그리고 FAIL 이 있으면 원인을 쉬운 말로 설명하고, 고칠 명령을 알려 줘. 고치기 전에 나에게 먼저 물어봐.
```

## 실제 결과 (2026-11-26, Claude Code 하위 에이전트, 모델 sonnet)

> 이 결과는 Claude Code(하위 에이전트, 모델 sonnet)가 위 프롬프트를 받아 실제로 실행한 기록이에요. 폴더는 수강생이 이 말을 치기 직전 상태(`week00-setup/hello.py` 만 있는 작업 폴더)이고, 명령은 가상환경의 `python` 으로 돌렸어요.

### Claude의 답
`week00-setup/hello.py` 를 실행했어요. 아래가 결과예요.

```text
═══ hello · 환경 점검
  OK   Python         3.12.9
  OK   pandas         import 됨 (버전 3.1.1)
  OK   matplotlib     import 됨 (버전 3.11.2)
  OK   requests       import 됨 (버전 2.34.2)
  OK   python-dotenv  import 됨 (버전 ?)
  OK   streamlit      import 됨 (버전 1.67.0)
  OK   scikit-learn   import 됨 (버전 1.9.1)
  OK   폴더 쓰기          이 폴더에 파일을 만들고 지울 수 있음

준비 완료. 1주차로 넘어가세요.
```

여덟 줄이 모두 OK 이고 맨 아래가 "준비 완료"예요. FAIL 이 없어서 원인을 설명하거나 고칠 명령을 드릴 게 없어요. 그래서 고치기 전에 여쭤볼 것도 없고, 아무 파일도 바꾸지 않았어요.

참고로 `python-dotenv` 의 버전이 `?` 로 나오는 것은 그 패키지가 버전 값을 달지 않아서이고 정상이에요. 이제 1주차로 넘어가면 돼요.

### 돌린 명령과 출력
```bash
cd ~/my-work
python week00-setup/hello.py
```
```text
═══ hello · 환경 점검
  OK   Python         3.12.9
  OK   pandas         import 됨 (버전 3.1.1)
  OK   matplotlib     import 됨 (버전 3.11.2)
  OK   requests       import 됨 (버전 2.34.2)
  OK   python-dotenv  import 됨 (버전 ?)
  OK   streamlit      import 됨 (버전 1.67.0)
  OK   scikit-learn   import 됨 (버전 1.9.1)
  OK   폴더 쓰기          이 폴더에 파일을 만들고 지울 수 있음

준비 완료. 1주차로 넘어가세요.
```
종료 코드는 0 이었어요.

### 바뀐 파일
없음 (`diff -ru before/ ~/my-work` 의 결과가 비었어요. 실행만 했고 `hello.py` 는 읽기만 했어요).

## 나와야 하는 것과 다르면
- 숫자는 같아야 한다: 맨 아래 줄이 "준비 완료", OK 줄이 8개(Python · 패키지 6개 · 폴더 쓰기), FAIL 0개. 버전 숫자(Python 3.12.x, pandas 등)는 컴퓨터마다 다를 수 있다.
- FAIL 이 나오면 Claude 는 "없음 → pip install ..." 안내를 쉬운 말로 풀고, 명령을 알려 주되 실행 전에 "고칠까요?"라고 되물어야 한다(프롬프트의 마지막 문장).
- Claude의 문장과 코드 모양은 실행할 때마다 다를 수 있다. 결과 표(OK/FAIL 줄)는 같아야 한다.
