"""이미지 표의 합쳐진 칸을 새 부탁말로 잘 읽는지 보기. 데이터는 안 바꾸고 imagetry_out.json에만 저장.
쓰는 법: python go.py <.env> <코드 폴더> imagetry_out.json  (환경 변수 SCRIPT=imagetry.py)"""
import json, os, sys
code, out = map(os.path.abspath, sys.argv[1:3])
os.chdir(code); sys.path.insert(0, code)
from bs4 import BeautifulSoup
from google import genai
import imageread as im
from crawl import get
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options={"retry_options": {"attempts": 1}})
data = {n["id"]: n for n in json.load(open("data/data.json", encoding="utf-8"))}
done = {}
for id in ("notice_10421", "acdnoti_10649"):
    url = data[id]["url"]
    done[id] = []
    for img in BeautifulSoup(get(url), "html.parser").select(".view_conts img"):
        for p in im.split(im.get_picture(img.get("src", ""), url)):
            done[id].append(im.read(client, p))
    json.dump(done, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(id, len(done[id]))
