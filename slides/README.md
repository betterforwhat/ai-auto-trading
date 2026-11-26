# 강의안(.pptx) 생성기

주차별 내용 파일(`content/weekNN.yaml`)을 넣으면 꾸준 강의안 디자인의 **편집 가능한 PowerPoint**를 만든다.
글자는 전부 텍스트 상자, 표는 실제 표다. 빛 번짐 배경만 레이아웃 배경 그림(`assets/bg.png`, 자동 생성)이다.

## 만드는 법

```bash
# 저장소 루트에서 (.venv 에 python-pptx 등이 설치되어 있어야 한다)
.venv/bin/python -m pip install -r slides/requirements.txt
.venv/bin/python slides/build_deck.py week05          # -> slides/out/week05.pptx
.venv/bin/python slides/build_deck.py week05 --pdf    # + 미리보기 PDF (/usr/local/bin/soffice)
.venv/bin/python slides/build_deck.py _sample --pdf   # 견본
```

글꼴은 `build_deck.py` 맨 위 `FONT_SANS`(기본 Noto Sans CJK KR), `FONT_MONO`(Menlo)에서 바꾼다. Pretendard를 설치했다면 `FONT_SANS = "Pretendard"`.

## 내용 파일 쓰는 법

```yaml
week: 5                       # 머리말 "5주차"
title: "알림에서\n모의 자동매매까지"
subtitle: 표지 부제
slides:
  - type: bullets             # 쪽 종류 (아래 표)
    section: 5-1 · 시작하며    # 머리말 "5주차 · ..." 의 뒤쪽. 없으면 덱 제목
    title: ...
    notes: 발표자 노트(진행 대본)  # 모든 쪽에 쓸 수 있음
    tag: 답 · 실제 실행 결과     # 오른쪽 위 주황 글씨(선택)
```

글 안의 표시: `**굵게**`(흰색) `==강조==`(주황, 쪽마다 한두 곳) `++좋음++`(초록) `~~나쁨~~`(빨강).
코드·터미널 안에서는 `[[주황]]` `[[+초록]]` `[[-빨강]]`, `#` 로 시작하는 줄은 흐린 주석색.
쪽 번호와 전체 쪽수는 자동이다. 제목은 2줄 이내(3줄이면 아래 내용과 겹칠 수 있다), 본문은 3~5줄을 권한다.

## 쪽 종류

| type | 필드 | 모양 |
|---|---|---|
| `cover` | `byline` (제목·부제는 덱의 `title`/`subtitle`, `title`/`lead`로 덮어쓰기) | 큰 제목 + 부제 + `꾸준` 서명 |
| `quote` | `text`, `source`, `lead` | 큰 인용문 + 출처 + 한 줄 |
| `chapter` | `title`, `lead`, `ask` | 장 표지, 아래에 선과 질문 |
| `bullets` | `title`, `lead`, `bullets: [문자열 또는 {label,text,sub}]`, `caption`, `src` | 선으로 나눈 3~5줄 |
| `two_col` | `title`, `left`, `right`, `caption` — 블록: `label` `strong` `sub` `bullets` `text` `code`(+`file`) `table{head,rows,widths,right,hot}` | 가운데 선 두 단 |
| `code` | `title`, `file`, `code`, `explain`(해설 한 줄), `size` | 코드 상자 + 해설 |
| `terminal` | `title`, `command`, `output`, `explain` | `$ 명령` + 출력 |
| `table` | `title`, `table{head,rows,widths,right,hot,size}`, `caption` | 실제 표. `hot`은 주황으로 칠할 행 번호(0부터) |
| `flow` | `title`, `steps: [{label,title,sub}]`, `now`(주황 단계 번호), `below: [블록...]` | 가로 단계 → 화살표 |
| `do_together` | `step`, `title`, `where: claude\|terminal`, `say`, `expect`, `steps`(진행 목록) | 같이 하기 |
| `quiz` | `title`, `choices`, `hint`, `reveal`(정답 번호를 주면 답 쪽) | 질문 쪽 |
| `checklist` | `title`, `items: [문자열 또는 {text,sub}]`, `caption` | □ 체크 목록 |
| `closing` | `title`, `lead`, `next`, `byline` | 마무리 + 다음 주 |

견본은 `content/_sample.yaml`(13가지 쪽 종류 모두 사용). 만든 뒤에는 PDF(또는 PowerPoint)에서 글자가 넘치는 쪽이 없는지 눈으로 확인한다.

## 덱 목록 (0~9주차)

내용 파일은 `content/weekNN.yaml`(해당 주 README에서만 가져온 내용), 결과는 `pptx/`와 `pdf/`에 `weekNN_제목` 이름으로 나온다. 내용 파일에 `slug: 제목`이 있으면 `pptx/`·`pdf/`에, 없으면(견본) `out/`에 쓴다.

| 주차 | 쪽수 | 파일 |
|---|---|---|
| 0주차 환경 준비 | 22 | `pptx/week00_환경준비.pptx` · `pdf/week00_환경준비.pdf` |
| 1주차 Python 기본기 | 27 | `pptx/week01_Python기본기.pptx` · `pdf/week01_Python기본기.pdf` |
| 2주차 데이터 | 28 | `pptx/week02_데이터.pptx` · `pdf/week02_데이터.pdf` |
| 3주차 규칙 | 25 | `pptx/week03_규칙.pptx` · `pdf/week03_규칙.pdf` |
| 4주차 과거 시험 | 25 | `pptx/week04_과거시험.pptx` · `pdf/week04_과거시험.pdf` |
| 5주차 모의 자동매매 | 34 | `pptx/week05_모의자동매매.pptx` · `pdf/week05_모의자동매매.pdf` |
| 6주차 안전장치 | 33 | `pptx/week06_안전장치.pptx` · `pdf/week06_안전장치.pdf` |
| 7주차 운영 화면 | 25 | `pptx/week07_운영화면.pptx` · `pdf/week07_운영화면.pdf` |
| 8주차 AI 예측 | 23 | `pptx/week08_AI예측.pptx` · `pdf/week08_AI예측.pdf` |
| 9주차 확장 | 27 | `pptx/week09_확장.pptx` · `pdf/week09_확장.pdf` |

다시 뽑는 법(저장소 루트에서, 한 주 또는 전체):

```bash
.venv/bin/python slides/build_deck.py week05 --pdf
for n in 00 01 02 03 04 05 06 07 08 09; do .venv/bin/python slides/build_deck.py week$n --pdf; done
```

내용을 쓸 때 주의: 표의 한 칸에 쉼표가 있으면 `"..."` 로 감싼다. 목록 항목에 `: ` 가 들어가면 따옴표로 감싼다. 코드 안의 `[[` 는 `\[[` 로 쓴다(`[[주황]]` 표시와 구분). `flow` 쪽에서 단계가 많으면 `title_size`·`sub_size` 로 글자를 줄인다.
