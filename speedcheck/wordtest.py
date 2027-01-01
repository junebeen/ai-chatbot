"""words.py 시험: 저장된 답에 얼마나 걸리는지, 일부러 넣은 엉뚱한 낱말을 찾는지 본다. AI를 부르지 않는다.
쓰는 법: python speedcheck/wordtest.py (코드 폴더에서)"""
import glob, json, os, random, sys, time
sys.path.insert(0, os.getcwd())
from words import strange
read = lambda p: json.load(open(p, encoding="utf-8"))
t = time.time()
pieces = read("data/pieces.json")
known = "\n".join([n["title"] + "\n" + n["body"] + "\n" + n.get("image_text", "") + "\n" + n["dept"] for n in read("data/data.json")]
                  + [p["text"] for p in pieces] + [json.dumps(read("data/cards.json"), ensure_ascii=False)]).lower()
by_url = {n["url"]: n for n in read("data/data.json")}
def near(r):  # 답의 출처 공지 글 (출처가 없으면 None: 모든 공지와 비교)
    ns = [by_url[s.rsplit(" ", 1)[1]] for s in r.get("sources", []) if s.rsplit(" ", 1)[1] in by_url]
    ids = {n["id"] for n in ns}
    return "\n".join([n["title"] + n["body"] + n.get("image_text", "") for n in ns] + [p["text"] for p in pieces if p["id"] in ids]).lower() if ns else None
print("공지 글 준비", round(time.time() - t, 2), "초,", len(known), "글자")
rows = [(os.path.basename(f), r) for f in sorted(glob.glob("speedcheck/out[0-9].json")) for r in read(f) if r.get("answer")]
t, hit = time.time(), 0
for f, r in rows:
    w = strange(r["answer"], known, r["question"], near(r))
    if w:
        hit += 1; print("걸림", f, r["id"], r["v"], w)
print(f"저장된 답 {len(rows)}개 중 {hit}개 걸림, 답 하나에 {(time.time() - t) / len(rows) * 1000:.1f}ms")
# 일부러 넣기: 답 가운데 낱말 하나를 엉뚱한 것으로 바꾸기
BAD = {"다른 나라 글자": ["申请", "提出", "締切", "заявка", "التسجيل", "สมัคร"], "영어": ["submitting", "deadlineed", "nghĩa", "registrarse"],
       "공지에 없는 한글": ["코끼리", "냉장고", "떡볶이", "쿵짝", "뷁", "헬리콥터"], "공지에 있는 한글": ["출력", "주차", "도서관", "졸업"], "떨어진 글자": ["ㅏ", "ㄹ"]}
rnd = random.Random(1)
for kind, words in BAD.items():
    n = ok = 0; miss = set()
    for f, r in rnd.sample(rows, 60):
        parts = r["answer"].split(" "); w = rnd.choice(words); parts[rnd.randrange(len(parts))] = w
        before, after = strange(r["answer"], known, r["question"], near(r)), strange(" ".join(parts), known, r["question"], near(r))
        n += 1; good = len(set(after) - set(before)) > 0; ok += good
        if not good: miss.add(w)
    print(f"일부러 넣은 {kind}: {n}개 중 {ok}개 찾음", "못 찾은 것:" if miss else "", *sorted(miss))
