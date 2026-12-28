import requests #웹페이지 받아오기
import time #시간
import os #os에서 동작

urls = {
    "notice": "https://kau.ac.kr/kaulife/notice.php?code=s1101&page=1",
    "acdnoti": "https://kau.ac.kr/kaulife/acdnoti.php?code=s1201&page=1",
} # url 이름들이고 여기서 뽑아옴 추가하고싶으면 여기에 아래로 넣으면 됨 (시작점)

# urls에서 이름이랑 주소를 하나씩 꺼내 반복 
for name, url in urls.items(): #반복문인데 python은 반복시작이랑 관계없이 다하면 끝임
    os.makedirs("data/list_" + name, exist_ok=True)
    for page in range(1, 6):
        page_url = url.replace("page=1", "page=" + str(page))
        response = requests.get(page_url) #response에 url에서 가져온 모든 정보 저장
        with open("data/list_" + name + "/" + str(page) + ".html", "w", encoding="utf-8") as f: 
            f.write(response.text) #response.text에 이름 html 저장
        print(name, "저장 완료", response.status_code)
        time.sleep(0.5)
