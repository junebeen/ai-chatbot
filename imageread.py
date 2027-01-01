# 공지에 있는 이미지의 글자 읽기. 본문이 있든 없든 이미지가 있으면 모두 읽어.
# 다시 실행하면 안 읽은 공지만 읽어. 못 읽은 이미지는 data/image_missing.json에 이유와 함께 남겨.
import base64
import hashlib
import io
import json
import os
import sys
import time
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from google import genai
from PIL import Image
from privacy import hide_people
from models import MAIN

PROMPT = """이 그림에 있는 글자를 제목부터 빠짐없이 그대로 적어 줘. 날짜와 요일은 특히 정확하게 적어. 표는 줄마다 칸을 | 로 나눠 적어. 여러 칸이 하나로 합쳐져 있으면 그 글을 합쳐진 칸마다 되풀이해 적어서 모든 줄의 칸 수를 맞춰. 없는 내용은 지어내지 말고, 설명도 붙이지 마. 글자가 없으면 '없음'이라고만 적어."""

# 1. 그림 하나 가져와서 흰 바탕 그림으로 바꾸기 (투명한 그림은 글자가 안 보여서)
def get_picture(src, url):
    if src.startswith("data:"):
        raw = base64.b64decode(src.split(",", 1)[1])
    else:
        page = requests.get(urljoin(url, src), timeout=20)
        page.raise_for_status()
        raw = page.content
        time.sleep(0.5)
    picture = Image.open(io.BytesIO(raw)).convert("RGBA")
    white = Image.new("RGBA", picture.size, "white")
    return Image.alpha_composite(white, picture).convert("RGB")

# 2. 세로로 긴 그림은 나누기. 글자가 잘리지 않게 가장 빈 줄에서 자르기
def split(picture):
    w, h = picture.size
    n = 1 if h / w < 1.55 else round(h / w)
    small = picture.convert("L").resize((200, h)).load()
    cuts = [0]
    for i in range(1, n):
        middle, near = h * i // n, h // (n * 4)
        rows = range(max(cuts[-1] + 50, middle - near), min(h - 50, middle + near))
        cuts.append(min(rows, key=lambda y: sum(abs(small[x, y] - small[x - 1, y]) for x in range(1, 200))))
    cuts.append(h)
    return [picture.crop((0, a, w, b)) for a, b in zip(cuts, cuts[1:])]

# 3. AI에게 읽어 달라고 하기 (서버가 바쁘면 4번까지)
def read(client, picture):
    png = io.BytesIO()
    picture.save(png, "PNG")
    for again in range(4):
        try:
            text = client.interactions.create(
                model=MAIN, store=False, timeout=90,
                input=[
                    {"type": "text", "text": PROMPT},
                    {"type": "image", "data": base64.b64encode(png.getvalue()).decode(), "mime_type": "image/png"},
                ],
            ).output_text.strip()
            time.sleep(5)
            return "" if text.strip("'. ") == "없음" else text
        except Exception as e:
            if "PerDay" in str(e):
                sys.exit("오늘 사용량을 다 썼어. 내일 다시 실행하면 이어서 해.")
            if again == 3:
                raise
            time.sleep(8)

def main():
    load_dotenv()
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options={"retry_options": {"attempts": 1}})
    with open("data/data.json", encoding="utf-8") as f:
        data = json.load(f)
    missing = {}
    if os.path.exists("data/image_missing.json"):
        with open("data/image_missing.json", encoding="utf-8") as f:
            missing = json.load(f)
    os.makedirs("data/image_text", exist_ok=True)
    done = {}  # 똑같은 그림은 한 번만 읽기

    # 4. 이미지가 있는데 아직 안 읽은 공지 모두 읽기
    for n in data:
        filename = "data/image_text/" + n["id"] + ".txt"
        page = "data/pages/" + n["id"] + ".html"
        if not n["has_image"] or os.path.exists(filename) or not os.path.exists(page):
            continue
        with open(page, encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), "html.parser")
        texts, failed = [], []
        for i, img in enumerate(soup.select(".view_conts img"), start=1):
            try:
                picture = get_picture(img.get("src", ""), n["url"])
                mark = hashlib.sha256(picture.tobytes()).hexdigest()
                if mark not in done:
                    done[mark] = "\n".join(t for t in (read(client, p) for p in split(picture)) if t)
                texts.append(done[mark])
            except Exception as e:
                failed.append(f"{i}번째 그림: {type(e).__name__} {getattr(getattr(e, 'response', None), 'status_code', '')}".strip())
        if failed:
            missing[n["id"]] = failed
        else:
            missing.pop(n["id"], None)
        with open(filename, "w", encoding="utf-8") as f:
            f.write(hide_people("\n\n".join(t for t in texts if t)))
        with open("data/image_missing.json", "w", encoding="utf-8") as f:
            json.dump(missing, f, ensure_ascii=False, indent=1)
        print("저장:", n["id"], "그림", len(texts), "장", "| 못 읽음: " + ", ".join(failed) if failed else "")

    # 5. 읽은 글자와 못 읽은 표시를 data.json에 합치기
    for n in data:
        filename = "data/image_text/" + n["id"] + ".txt"
        if os.path.exists(filename):
            with open(filename, encoding="utf-8") as f:
                n["image_text"] = f.read()
        n.pop("image_missing", None)
        if n["has_image"] and n["id"] in missing:
            n["image_missing"] = True
    with open("data/data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("data.json에 합치기 완료 | 이미지를 못 읽은 공지:", len(missing), list(missing))

if __name__ == "__main__":
    main()
