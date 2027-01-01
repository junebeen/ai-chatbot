"""정답 공지가 검색에서 몇 등인지 보고, 질문 벡터를 저장하기 (답하는 AI는 안 부름).
쓰는 법: python go.py <.env> <코드 폴더> rank_out.json  (환경 변수 SCRIPT=rank.py)"""
import json, os, sys, time
here = os.path.dirname(os.path.abspath(__file__)); code, out = map(os.path.abspath, sys.argv[1:3])
os.chdir(code); sys.path.insert(0, code)
import search as finder
done = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else {}
make = finder.question_vector
for name in ("questions8.json", "questions11.json"):
    for q in json.load(open(os.path.join(here, name), encoding="utf-8")):
        if q["id"] in done:
            continue
        vector = list(make(q["question"]))
        finder.question_vector = lambda text: vector
        ids = [n["id"] for n in finder.search(q["question"], k=30)]
        done[q["id"]] = {"question": q["question"], "source": q["source"], "ids": ids, "vector": [round(float(x), 6) for x in vector]}
        json.dump(done, open(out, "w", encoding="utf-8"), ensure_ascii=False)
        time.sleep(0.8)
print("끝", len(done))
