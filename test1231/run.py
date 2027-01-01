"""같은 질문을 고치기 전 코드와 고친 코드에 번갈아 한 번씩 묻고 답을 저장한다. 정답표(key)는 챗봇에 주지 않는다.
쓰는 법: python run.py <코드 폴더> <결과 파일> <질문 번호 하나> (환경 변수 GEMINI_API_KEY는 부르는 쪽에서 넣기)"""
import json, os, sys, time, io, contextlib
code, out, no = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3])
here = os.path.dirname(os.path.abspath(__file__))
q = next(x for x in json.load(open(os.path.join(here, "questions.json"), encoding="utf-8")) if x["no"] == no)
os.chdir(code); sys.path.insert(0, code)
import answer as bot
row, log, start = {"no": no, "question": q["question"]}, io.StringIO(), time.time()
try:
    with contextlib.redirect_stdout(log):
        row.update(bot.answer(q["question"]))
except Exception as e:
    row["error"] = type(e).__name__
row["seconds"] = round(time.time() - start, 1)
row["log"] = [x for x in log.getvalue().splitlines() if x.strip()][:20]
done = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else []
json.dump(done + [row], open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(no, row["seconds"], row.get("error", ""), flush=True)
