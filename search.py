import json
import math
import os
import re
from datetime import date, timedelta
from dotenv import load_dotenv
from google import genai
from facts import now_kst
from models import EMBED, EMBED_SIZE
from series import asked_times, mark_series, spread, time_weight

# 1. 키, 공지, 벡터 불러오기
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

with open("data/data.json", encoding="utf-8") as f:
    data = json.load(f)
with open("data/vectors.json", encoding="utf-8") as f:
    vectors = json.load(f)
with open("data/pieces.json", encoding="utf-8") as f:
    pieces = json.load(f)  # 첨부파일을 1500글자씩 자른 조각들

# 가장 새 공지에서 90일 안에 올라온 공지를 "최근 공지"로 정하기
newest = date.fromisoformat(max(n["date"] for n in data))
recent = str(newest - timedelta(days=90))

# 2. 글을 두 글자씩 자르는 함수
def cut(text):
    pieces = set()
    for word in re.findall(r"[가-힣]+|[a-zA-Z]+|[0-9]+", text.lower()):
        if len(word) == 1:
            continue
        for i in range(len(word) - 1):
            pieces.add(word[i:i + 2])
    return pieces

# 3. 공지마다 제목 조각, 본문 조각 만들어 두기
count = {}
for n in data:
    n["title_cut"] = cut(n["title"])
    n["body_cut"] = cut(n["body"] + " " + n.get("image_text", ""))
    for p in n["title_cut"] | n["body_cut"]:
        count[p] = count.get(p, 0) + 1

mark_series(data)  # 학기마다 되풀이되는 공지끼리 묶어 두기

# 첨부 조각도 두 글자씩 자르고, 어느 공지 것인지 묶어 두기
files = {}
for piece in pieces:
    piece["cut"] = cut(piece["text"])
    files.setdefault(piece["id"], []).append(piece)

# 4. 키워드로 찾기: 겹치는 글자가 많은 순서
def weight(p):
    return math.log(len(data) / count.get(p, 1)) + 0.1

# 공지에는 다른 말로 적혀 있는 것들. 왼쪽 말이 질문에 있으면 오른쪽 말로도 찾기
SAME = {
    "해외|외국|유학": "해외 어학연수 교환학생 글로벌 캠프 국제교류",
    "돈|알바": "근로 장학 지원금 멘토",
    "다른 ?학교|타대": "학점교류",
    "기숙사": "생활관",
}

def keyword_search(question):
    words = cut(question)
    for word, others in SAME.items():
        if re.search(word, question):
            words |= cut(others)
    results = []
    for n in data:
        title = sum(weight(p) for p in words & n["title_cut"]) * 3
        body = sum(weight(p) for p in words & n["body_cut"])
        # 첨부는 제일 많이 겹치는 조각 하나만, 본문보다 조금 약하게 보기
        file = max((sum(weight(p) for p in words & piece["cut"]) for piece in files.get(n["id"], [])), default=0)
        score = title + max(body, file * 0.7)
        if score > 0:
            results.append((score, n["date"], n))
    results.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [r[2] for r in results]

# 5. 벡터로 찾기: 뜻이 가까운 순서
def question_vector(question):
    try:
        answer = client.models.embed_content(
            model=EMBED,
            contents="task: search result | query: " + question,
            config={"output_dimensionality": EMBED_SIZE},
        )
        return answer.embeddings[0].values
    except Exception as e:
        print("벡터 검색 실패, 키워드로만 찾기:", type(e).__name__)
        return None

# 두 숫자 목록을 짝지어 곱하고 모두 더하기 (sumprod는 파이썬 3.12부터 있고 네 배쯤 빨라. 없으면 천천히 계산)
def close(a, b):
    if hasattr(math, "sumprod"):
        return math.sumprod(a, b)
    return sum(x * y for x, y in zip(a, b))

def vector_search(q):
    results = []
    for n in data:
        scores = [close(q, piece["vector"]) for piece in files.get(n["id"], [])]
        if n["id"] in vectors:
            scores.append(close(q, vectors[n["id"]]))
        if scores:
            results.append((max(scores), n["date"], n))
    results.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [r[2] for r in results]

# 6. 두 등수를 점수로 바꿔서 합치기 (벡터는 2배, 최근 공지는 1.1배)
def search(question, k=5, before=()):
    q = question_vector(question)
    points = {}
    rankings = [(1, keyword_search(question)), (2, vector_search(q) if q else [])]
    for power, ranking in rankings:
        for rank, n in enumerate(ranking[:30], start=1):
            points[n["id"]] = points.get(n["id"], 0) + power / (rank + 10)
    for n in data:
        if n["id"] in points and n["date"] >= recent:
            points[n["id"]] *= 1.1
    # 되풀이되는 공지는 질문의 시기와 안 맞는 것(시기가 없으면 지난 것)을 아래로
    asked = asked_times(question, now_kst().date())
    for n in data:
        if n["id"] in points:
            points[n["id"]] *= time_weight(n, asked)
    best = sorted(data, key=lambda n: points.get(n["id"], 0), reverse=True)
    best = [n for n in spread(best[:k]) if n["id"] in points]
    # 앞 답에 쓴 공지(before: 주소들)가 있으면 8등 다음에 끼워 넣기
    old = [n for n in data if n["url"] in before and n not in best[:8]]
    best = best[:8] + old + [n for n in best[8:] if n not in old]

    # 첨부 조각 붙여 주기: 1등 공지는 8개까지, 2~8등 공지는 합쳐서 4개 (뜻이 가깝고, 같은 단어도 많으면 더 위로)
    words = cut(question)
    total = sum(weight(p) for p in words) or 1
    parts = []
    for n in best[:8 + len(old)]:
        for piece in files.get(n["id"], []):
            same = sum(weight(p) for p in words & piece["cut"]) / total
            score = (close(q, piece["vector"]) if q else 0) + 0.02 * same
            parts.append((score, piece["id"], piece["text"]))
    parts.sort(reverse=True)
    first = [p for p in parts if p[1] == best[0]["id"]][:8]
    ids = [n["id"] for n in old]  # 앞 답에 쓴 공지들은 따로 4개
    others = [p for p in parts if p[1] != best[0]["id"] and p[1] not in ids][:4]
    parts = first + others + [p for p in parts if p[1] in ids][:4]
    return [{**n, "file_part": "\n".join(text for score, id, text in parts if id == n["id"])} for n in best]

# 7. 직접 질문해 보기
if __name__ == "__main__":
    while True:
        question = input("\n질문 (끝내려면 엔터): ")
        if question == "":
            break
        for n in search(question):
            print(n["date"], n["title"])
