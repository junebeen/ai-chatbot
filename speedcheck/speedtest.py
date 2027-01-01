"""생각하는 정도(thinking_level)만 바꿔서 같은 질문을 번갈아 묻고, 단계별 시간과 답을 저장한다. 정답표는 챗봇에 주지 않는다.
쓰는 법: python speedtest.py <코드 폴더> <결과 파일> <실험들 예: A,B> <one|list|all> [--max 110] [--limit 30] [--gap 12] [--fake]
  A = medium, B = low, C = minimal, D = low + 메모 (검사에 걸려 다시 쓸 때는 셋 다 medium)
.env는 코드 폴더에 있는 것을 챗봇 코드가 스스로 읽는다. 키는 출력하지 않는다.
이미 결과 파일에 있는 (질문, 실험)은 건너뛰므로 끊기면 같은 명령으로 이어서 하면 된다."""
import argparse, contextlib, io, json, os, re, sys, threading, time
p = argparse.ArgumentParser()
p.add_argument("code"); p.add_argument("out"); p.add_argument("variants"); p.add_argument("types")
p.add_argument("--vectors"); p.add_argument("--ids", default=""); p.add_argument("--questions", default="questions.json"); p.add_argument("--max", type=int, default=110); p.add_argument("--limit", type=int, default=99)
p.add_argument("--gap", type=float, default=12); p.add_argument("--fake", action="store_true")
a = p.parse_args()
if a.vectors:
    a.vectors = os.path.abspath(a.vectors)
here, out, code = os.path.dirname(os.path.abspath(__file__)), os.path.abspath(a.out), os.path.abspath(a.code)
os.chdir(code); sys.path.insert(0, code)
if a.fake:
    os.environ["GEMINI_API_KEY"] = "fake"
import answer as bot, search as finder

LEVEL = {"A": "medium", "B": "low", "C": "minimal", "D": "low", "E": "low", "F": "low", "G": "medium", "H": "low", "I": "low", "J": "low", "K": "low"}  # D = low + 답 앞에 메모 쓰기
MODEL = {"H": "gemini-4-hydrogen", "I": "gemini-3.8-flash", "J": "gemini-3.6-flash"}  # 첫 답만 더 똑똑한 모델에게 묻기 (한 번만, 다른 모델로 넘어가지 않음)
MEMO = bot.MEMO
FIX = list(bot.TRIES)  # 다시 쓰기는 원래대로 medium
calls, lock, step = [], threading.Lock(), {}

def ask_once(prompt, rules, model, level, seconds):
    row = {"model": model, "level": level, "chars": len(prompt) + len(rules), "fix": "[검사에서 걸린 곳]" in prompt}
    mine, t = calls, time.time()
    with lock:
        mine.append(row)
    try:
        if a.fake:
            time.sleep(0.05); row["sec"] = 0.05
            return "", "휴학 신청은 2027. 2. 10.(수)부터예요.\n출처: 1"
        r = bot.client.interactions.create(model=model, system_instruction=rules, input=prompt,
                                           generation_config={"thinking_level": level, **({"temperature": {"E": 0, "F": 0.5}[heat]} if heat in "EF" else {})}, store=False, timeout=seconds)
        u = r.usage
        row.update(sec=round(time.time() - t, 2), input=u.total_input_tokens, cached=u.total_cached_tokens,
                   thought=u.total_thought_tokens, output=u.total_output_tokens)
        row["raw"] = r.output_text.strip()
        return bot.drop_memo(row["raw"])
    except Exception as e:
        row.update(sec=round(time.time() - t, 2), error=type(e).__name__, why=str(getattr(e, "status_code", "")) or str(getattr(e, "code", "")), limit=re.findall(r"[^.\n]{0,80}(?:per ?day|per ?minute)[^.\n]{0,60}", str(e), re.I)[:2])
        raise
bot.ask_once = ask_once

def timed(module, name):
    f = getattr(module, name)
    def g(*x, **k):
        t = time.time()
        try:
            return f(*x, **k)
        finally:
            step[name] = round(step.get(name, 0) + time.time() - t, 3)
    setattr(module, name, g)
if a.fake:
    finder.question_vector = lambda q: finder.pieces[0]["vector"]
if a.vectors:  # 저장해 둔 질문 벡터가 있으면 다시 만들지 않기 (이때는 벡터 만드는 시간이 0초로 찍힘)
    saved, make = json.load(open(a.vectors, encoding="utf-8")), finder.question_vector
    finder.question_vector = lambda q: saved.get(q) or make(q)
timed(finder, "question_vector"); timed(bot, "search"); timed(bot, "problems")
real_ask = bot.ask_ai
# 기본값 tries=TRIES는 함수를 만들 때 정해지므로, 첫 답(tries를 안 줌)만 실험의 생각 정도로 바꾸기
bot.ask_ai = lambda prompt, rules, tries=None: real_ask(prompt, rules, now_tries if tries is None or tries is bot.TRIES else tries)

qs = [q for q in json.load(open(os.path.join(here, a.questions), encoding="utf-8")) if a.types in ("all", q["type"]) and (not a.ids or q["id"] in a.ids.split(","))][:a.limit]
done = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else []
have, used = {(r["id"], r["v"]) for r in done if "error" not in r}, sum(len(r["calls"]) for r in done)
variants = a.variants.split(",")
for i, q in enumerate(qs):
    turn = i % len(variants)
    for v in variants[turn:] + variants[:turn]:  # 먼저 묻는 쪽을 번갈아 바꾸기
        if (q["id"], v) in have:
            continue
        if used >= a.max:
            sys.exit(f"호출 {used}번: 정한 수를 다 써서 멈춤")
        bot.SAVED.clear(); calls, log = [], io.StringIO(); step.clear()
        now_tries = [(m, LEVEL[v] if n < 2 else lv, s) for n, (m, lv, s) in enumerate(FIX)]
        small = v == "K" and not (bot.broad(q["question"]) or bot.many(q["question"]))
        bot.FULL, bot.MORE = (5, 10) if small else (8, 22)  # K = D와 같고, 답이 하나인 질문이면 공지를 덜 보여 주기
        if v in MODEL:
            now_tries = [(MODEL[v], LEVEL[v], 40)]
        bot.MEMO = MEMO if v in "DEFGHIJK" else ""
        heat = v  # E, F = D와 같고 temperature만 0, 0.5 (엉뚱한 낱말이 줄어드는지)
        row, t = {"id": q["id"], "type": q["type"], "v": v, "question": q["question"], "at": time.strftime("%H:%M:%S")}, time.time()
        try:
            with contextlib.redirect_stdout(log):
                r = bot.answer(q["question"])
            row.update(answer=r["answer"], sources=[s["title"].strip() + " " + s["url"] for s in r["sources"]])
        except Exception as e:
            row["error"] = type(e).__name__
        row.update(sec=round(time.time() - t, 2), step=dict(step), calls=list(calls), log=[x for x in log.getvalue().splitlines() if x.strip()][:20])
        used += len(calls); done.append(row)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(done, f, ensure_ascii=False, indent=1)
        print(q["id"], v, row["sec"], "초, 호출", len(calls), row.get("error", ""), flush=True)
        if not a.fake:
            time.sleep(max(0, a.gap - (time.time() - t)))
print("끝. 호출", used, "번")
