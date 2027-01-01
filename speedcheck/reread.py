"""합쳐진 칸이 사라진 표가 있는 공지의 그림을 다시 읽기. data/는 안 바꾸고 결과 파일에만 저장. 끊기면 같은 명령으로 이어서 하기.
쓰는 법: python go.py <.env> <코드 폴더> reread_out.json  (환경 변수 SCRIPT=reread.py)"""
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__)); code, out = map(os.path.abspath, sys.argv[1:3])
os.chdir(code); sys.path.insert(0, code)
from bs4 import BeautifulSoup
from google import genai
import imageread as im
from crawl import get
from privacy import hide_people
MOST = 220  # AI를 부르는 횟수의 한도
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"), http_options={"retry_options": {"attempts": 1}})
data = {n["id"]: n for n in json.load(open("data/data.json", encoding="utf-8"))}
done = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else {}
calls = bad = 0
for id in json.load(open(os.path.join(here, "reread_ids.json"), encoding="utf-8")):
    if "text" in done.get(id, {}):
        continue
    url, texts = data[id]["url"], []
    try:
        for img in BeautifulSoup(get(url), "html.parser").select(".view_conts img"):
            parts = []
            for p in im.split(im.get_picture(img.get("src", ""), url)):
                if calls >= MOST:
                    sys.exit(f"{calls}번 불러서 멈춤")
                calls += 1
                parts.append(im.read(client, p))
            texts.append("\n".join(t for t in parts if t))
        done[id] = {"text": hide_people("\n\n".join(t for t in texts if t)), "pictures": len(texts)}; bad = 0
    except Exception as e:
        done[id] = {"error": type(e).__name__}; bad += 1
    json.dump(done, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(id, len(texts), done[id].get("error", ""), flush=True)
    if bad >= 3:
        sys.exit("오류가 이어져서 멈춤")
print("끝. 부른 횟수", calls)
