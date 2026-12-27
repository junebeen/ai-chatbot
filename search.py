import json
import math
import os
import re
from datetime import date, timedelta
from dotenv import load_dotenv
from google import genai

# 1. 키, 공지, 벡터 불러오기
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

with open("data.json", encoding="utf-8") as f:
    data = json.load(f)
with open("vectors.json", encoding="utf-8") as f:
    vectors = json.load(f)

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

# 4. 키워드로 찾기: 겹치는 글자가 많은 순서
def keyword_search(question):
    results = []
    for n in data:
        score = 0
        for p in cut(question):
            if p not in count:
                continue
            weight = math.log(len(data) / count[p]) + 0.1
            if p in n["title_cut"]:
                score += weight * 3
            if p in n["body_cut"]:
                score += weight
        if score > 0:
            results.append((score, n["date"], n))
    results.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [r[2] for r in results]

# 5. 벡터로 찾기: 뜻이 가까운 순서
def vector_search(question):
    try:
        answer = client.models.embed_content(
            model="gemini-embedding-2",
            contents="task: search result | query: " + question,
            config={"output_dimensionality": 768},
        )
    except Exception as e:
        print("벡터 검색 실패, 키워드로만 찾기:", type(e).__name__)
        return []
    q = answer.embeddings[0].values
    results = []
    for n in data:
        if n["id"] in vectors:
            score = sum(a * b for a, b in zip(q, vectors[n["id"]]))
            results.append((score, n["date"], n))
    results.sort(key=lambda r: (r[0], r[1]), reverse=True)
    return [r[2] for r in results]

# 6. 두 등수를 점수로 바꿔서 합치기 (벡터는 2배, 최근 공지는 1.1배)
def search(question, k=5):
    points = {}
    rankings = [(1, keyword_search(question)), (2, vector_search(question))]
    for power, ranking in rankings:
        for rank, n in enumerate(ranking[:30], start=1):
            points[n["id"]] = points.get(n["id"], 0) + power / (rank + 10)
    for n in data:
        if n["id"] in points and n["date"] >= recent:
            points[n["id"]] *= 1.1
    best = sorted(data, key=lambda n: points.get(n["id"], 0), reverse=True)
    return [n for n in best[:k] if n["id"] in points]

# 7. 직접 질문해 보기
if __name__ == "__main__":
    while True:
        question = input("\n질문 (끝내려면 엔터): ")
        if question == "":
            break
        for n in search(question):
            print(n["date"], n["title"])
