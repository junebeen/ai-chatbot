import requests #html 뽑아오기

urls = {
    "notice": "https://kau.ac.kr/kaulife/notice.php",
    "acdnoti": "https://kau.ac.kr/kaulife/acdnoti.php",
} # url 이름들이고 여기서 뽑아옴 추가하고싶으면 여기에 아래로 넣으면 됨

# urls에서 이름이랑 주소를 하나씩 꺼내 반복 
for name, url in urls.items(): #반복문인데 python은 반복시작이랑 관계없이 다하면 끝임
    response = requests.get(url) #response에 url에서 가져온 모든 정보 저장
    with open(name + ".html", "w", encoding="utf-8") as f: 
        f.write(response.text) #response.text에 이름 html 저장
    print(name, "저장 완료", response.status_code)
