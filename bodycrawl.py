import json
import os
import time
import requests
from urllib.parse import urlparse, parse_qs

# 1. 공지 목록 불러오기
with open("data/notices.json", encoding="utf-8") as f: #책펴기
    notices = json.load(f) #보기 공지 제목 url

os.makedirs("data/pages", exist_ok=True) #폴더만들기

for n in notices: 
    url = n["url"]#url 가져오기

    # 2. 파일 이름 만들기 (예: data/pages/notice_11634.html)
    parsed = urlparse(url)
    board = parsed.path.split("/")[-1].replace(".php", "")
    seq = parse_qs(parsed.query)["seq"][0] #왼쪽에서 오른쪽으로 한 단계씩 글자를 깎기
    filename = "data/pages/" + board + "_" + seq + ".html"

    # 3. 이미 받은 건 건너뛰기
    if os.path.exists(filename):
        print("이미 있음, 건너뜀:", filename)
        continue

    # 4. 접속해서 저장하기
    response = requests.get(url)
    if response.status_code != 200:
        print("멈춤! 상태 코드:", response.status_code)
        break
    with open(filename, "w", encoding="utf-8") as f:
        f.write(response.text)
    print("저장:", filename)
    time.sleep(0.5)