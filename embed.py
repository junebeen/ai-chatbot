import json
import os
import time
from dotenv import load_dotenv
from google import genai

# 1. 키와 공지 불러오기
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

with open("data.json", encoding="utf-8") as f:
    data = json.load(f)

# 2. 전에 만들어 둔 벡터가 있으면 이어서 하기
vectors = {}
if os.path.exists("vectors.json"):
    with open("vectors.json", encoding="utf-8") as f:
        vectors = json.load(f)

for i, n in enumerate(data):
    if n["id"] in vectors:
        continue

    # 3. 공지 하나를 숫자 768개로 바꾸기
    text = (n["body"] + " " + n.get("image_text", ""))[:3000]
    answer = client.models.embed_content(
        model="gemini-embedding-2",
        contents="title: " + n["title"] + " | text: " + text,
        config={"output_dimensionality": 768},
    )
    vectors[n["id"]] = [round(x, 5) for x in answer.embeddings[0].values]

    # 4. 하나 할 때마다 저장하기
    with open("vectors.json", "w", encoding="utf-8") as f:
        json.dump(vectors, f)
    print(i + 1, "/", len(data), n["title"])
    time.sleep(2)

print("끝:", len(vectors), "개")
