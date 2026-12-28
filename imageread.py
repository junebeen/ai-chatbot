import base64
import io
import json
import os
import time
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from google import genai
from PIL import Image
from urllib.parse import urljoin

# 1. 키와 공지 불러오기
load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

with open("data/data.json", encoding="utf-8") as f:
    data = json.load(f)

# 2. 본문이 빈 공지만 고르기
targets = []
for n in data:
    if n["body"] == "" and n["has_image"]:
        targets.append(n)
print("읽을 공지:", len(targets), "개")

os.makedirs("data/image_text", exist_ok=True)

for n in targets:
    # 3. 이미 읽은 건 건너뛰기
    filename = "data/image_text/" + n["id"] + ".txt"
    if os.path.exists(filename):
        print("이미 있음, 건너뜀:", filename)
        continue

    # 4. 공지에 있는 그림 전부 찾기
    with open("data/pages/" + n["id"] + ".html", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    texts = []
    for img in soup.select(".view_conts img"):
        # 5. 그림 가져와서 png로 바꾸기
        src = img["src"]
        if src.startswith("data:"):
            raw = base64.b64decode(src.split(",")[1])
        else:
            raw = requests.get(urljoin(n["url"], src)).content
        picture = Image.open(io.BytesIO(raw)).convert("RGBA")
        white = Image.new("RGBA", picture.size, "white")
        picture = Image.alpha_composite(white, picture).convert("RGB")
        picture.save("data/test.png")

        # 6. AI에게 읽어 달라고 하기
        with open("data/test.png", "rb") as f:
            png = base64.b64encode(f.read()).decode()
        answer = client.interactions.create(
            model="gemini-3.5-flash-lite",
            input=[
                {"type": "text", "text": "이 그림에 있는 글자를 제목부터 빠짐없이 그대로 적어 줘. 날짜와 요일은 특히 정확하게 적어. 없는 내용은 지어내지 마."},
                {"type": "image", "data": png, "mime_type": "image/png"},
            ],
        )
        texts.append(answer.output_text)
        time.sleep(5)

    # 7. 읽은 글자 저장하기
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(texts))
    print("저장:", filename, "그림", len(texts), "장")

# 8. 읽은 글자를 data.json에 합치기
for n in data:
    filename = "data/image_text/" + n["id"] + ".txt"
    if os.path.exists(filename):
        with open(filename, encoding="utf-8") as f:
            n["image_text"] = f.read()

with open("data/data.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
print("data.json에 합치기 완료")