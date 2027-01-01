# KAU 공지 챗봇

한국항공대학교 공지를 모아 두고, 질문하면 공지에서 찾아 답하는 챗봇이에요.

## 파일마다 하는 일

| 하는 일 | 파일 |
|---|---|
| 화면 | `app.py` |
| 채점용 API (Vercel에 올리는 주소) | `api.py`, 설정은 `pyproject.toml`과 `vercel.json` |
| 사이트가 잠들지 않게 들어가 보기 | `awake.py` |
| 심사용 API가 잠들지 않게 사이트에서 2분마다 부르기 | `api_awake.py` |
| 답 만들기 | `answer.py` |
| 질문에 맞는 공지 찾기 | `search.py` |
| 비슷한 공지 중 다른 학기 것을 골라 올 때 | `series.py` |
| 글에서 날짜와 금액 뽑기, 일정 상태 계산하기 | `facts.py` |
| 답의 날짜, 금액, 상태가 공지와 맞는지 검사하기 | `check.py` |
| AI에게 보낼 글 줄이기 | `shorten.py` |
| 사이트에서 답을 읽기 쉽게 꾸미기 | `view.py` |
| 답하기에 더한 기능: 되묻기, 이어서 물어보기, 예상 질문 (사이트만) | `answer_add.py` (예상 질문을 띄우는 부분은 `answer_add.js`) |
| 답에 섞인 엉뚱한 낱말과 빠진 시간 찾기 | `garble.py` |
| 답에서 빠진 일정 채우기 | `schedule.py` |
| AI 모델 이름 | `models.py` |
| 새 공지 업데이트 (아래 단계를 순서대로 실행) | `update.py` |
| 1. 새 공지와 바뀐 공지 가져오기 | `collect.py` (아래 다섯 파일을 순서대로 부르기만 해) |
| 1-1. 목록 가져오기 | `crawl.py` |
| 1-2. 목록 다듬기 | `trim.py` |
| 1-3. 본문 가져오기 | `bodycrawl.py` |
| 1-4. 본문 다듬기 | `bodytrim.py` |
| 1-5. 전에 있던 공지와 합치기 | `merge.py` |
| 2. 첨부파일 읽기 | `fileread.py` |
| 3. 이미지 읽기 | `imageread.py` |
| 4. 일정 카드 만들기 | `cards.py` |
| 5. 검색용 숫자 만들기 | `embed.py` |
| 학생 명단 빼기 | `privacy.py` |

## 채점용 API

`POST /api/chat`에 `{"question": "휴학 신청 언제까지야?"}`를 보내면 `answer`(답), `sources`(출처 공지의 주소 목록), `gen_time`(걸린 시간, 1000분의 1초)을 돌려줘요. 답을 못 만들면 503 오류를 돌려줘요.

`main`이 바뀌면 Vercel이 알아서 새로 올려요. 키는 Vercel의 Settings > Environment Variables에 `GEMINI_API_KEY`로 넣어요.

## 직접 업데이트하기

```
pip install -r requirements-update.txt
python update.py
```

`.env`에 `GEMINI_API_KEY`가 있어야 해요. 새로 생기거나 바뀐 공지만 처리하고, 실패한 것은 다시 실행하면 이어서 해요.

GitHub에서는 `.github/workflows/update.yml`이 이것을 정해진 시간에 실행해요. 키는 저장소의 Settings > Secrets and variables > Actions에 `GEMINI_API_KEY`로 넣어요.

## 이럴 때는 여기를 고치기

| 상황 | 고칠 곳 |
|---|---|
| 업데이트 시간을 바꾸고 싶을 때 | `.github/workflows/update.yml`의 `cron` (한국 시간에서 9시간 빼기) |
| 게시판을 늘리고 싶을 때 | `crawl.py`의 `BOARDS` |
| "목록에서 공지를 하나도 못 찾았어"가 나올 때 | `trim.py`의 `read_list` |
| 공지마다 "못 연 공지"가 나올 때 | `bodytrim.py`의 `read_page` |
| AI 모델을 바꿀 때 | `models.py` |
| 답하는 말투나 규칙을 바꿀 때 | `answer.py`의 `RULES` |
| 안 읽을 첨부 이름을 더할 때 | `privacy.py`의 `PEOPLE` |
| 업데이트 단계를 더하거나 뺄 때 | `update.py`의 `STEPS` |
