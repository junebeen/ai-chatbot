import hashlib
import json
import os
import time
from dotenv import load_dotenv
from google import genai

# 1. 키와 공지 불러오기
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

with open("data/data.json", encoding="utf-8") as f:
    data = json.load(f)

# 2. 전에 만들어 둔 벡터가 있으면 이어서 하기
vectors = {}
if os.path.exists("data/vectors.json"):
    with open("data/vectors.json", encoding="utf-8") as f:
        vectors = json.load(f)

# 어떤 글로 만든 벡터인지 표시해 두고, 글이 바뀌었으면 다시 만들기
marks = {}
if os.path.exists("data/vector_marks.json"):
    with open("data/vector_marks.json", encoding="utf-8") as f:
        marks = json.load(f)

for i, n in enumerate(data):
    # 3. 공지 하나를 숫자 768개로 바꾸기
    text = (n["body"] + " " + n.get("image_text", ""))[:3000]
    mark = hashlib.sha256((n["title"] + text).encode()).hexdigest()[:16]
    if n["id"] in vectors and marks.get(n["id"]) == mark:
        continue
    answer = client.models.embed_content(
        model="gemini-embedding-2",
        contents="title: " + n["title"] + " | text: " + text,
        config={"output_dimensionality": 768},
    )
    vectors[n["id"]] = [round(x, 5) for x in answer.embeddings[0].values]
    marks[n["id"]] = mark

    # 4. 하나 할 때마다 저장하기
    with open("data/vectors.json", "w", encoding="utf-8") as f:
        json.dump(vectors, f)
    with open("data/vector_marks.json", "w", encoding="utf-8") as f:
        json.dump(marks, f)
    print(i + 1, "/", len(data), n["title"])
    time.sleep(2)

print("공지 끝:", len(vectors), "개")

# 5. 첨부파일 글자를 1500글자씩 자르기 (앞뒤 200글자는 겹치게, 공지 하나에 20조각까지)
SIZE, STEP, MOST = 1500, 1300, 20
old = {}
if os.path.exists("data/pieces.json"):
    with open("data/pieces.json", encoding="utf-8") as f:
        old = {p["id"] + p["text"]: p for p in json.load(f)}

pieces = []
for n in data:
    # 졸업자, 미복학자 명단처럼 학생 정보가 든 파일은 챗봇에 안 넣기
    parts = n.get("file_text", "").split("\n\n[첨부: ")
    text = "\n\n[첨부: ".join(p for p in parts if "명단" not in p.split("\n")[0])
    for start in list(range(0, max(len(text) - 200, 1), STEP))[:MOST]:
        part = text[start:start + SIZE]
        if part.strip():
            pieces.append({"id": n["id"], "title": n["title"], "text": part})

# 6. 조각도 하나씩 숫자로 바꾸기 (전에 해 둔 건 다시 안 하기)
for i, p in enumerate(pieces):
    title = p.pop("title")
    if p["id"] + p["text"] in old:
        p["vector"] = old[p["id"] + p["text"]]["vector"]
        continue
    # 무료는 1분에 3만 토큰까지라서, 넘치면 30초 쉬고 다시 하기 (10번까지)
    for again in range(10):
        try:
            answer = client.models.embed_content(
                model="gemini-embedding-2",
                contents="title: " + title + " | text: " + p["text"],
                config={"output_dimensionality": 768},
            )
            break
        except Exception as e:
            if getattr(e, "code", None) not in (429, 503) or again == 9:
                raise
            print("한도에 걸려서 30초 쉬기")
            time.sleep(30)
    p["vector"] = [round(x, 5) for x in answer.embeddings[0].values]
    old[p["id"] + p["text"]] = p
    if i % 20 == 0:
        print("첨부 조각", i + 1, "/", len(pieces))
        with open("data/pieces.json", "w", encoding="utf-8") as f:
            json.dump(list(old.values()), f, ensure_ascii=False)
    time.sleep(2)

with open("data/pieces.json", "w", encoding="utf-8") as f:
    json.dump(pieces, f, ensure_ascii=False)
print("첨부 끝:", len(pieces), "조각")
