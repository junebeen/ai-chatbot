"""저장해 둔 답을 공지와 다시 견주게 하는 실험 (한 번 더 묻기). 답을 얼마나 바로잡는지, 맞는 답을 망치지 않는지 보기.
쓰는 법: python look.py <코드 폴더> <결과 파일>   (go.py가 키를 넘겨서 불러 준다: 환경 변수 SCRIPT=look.py)
  V = 답에 쓴 공지만 넉넉히 보여 주기, W = 처음 보여 준 공지를 모두 보여 주기"""
import json, os, re, sys, time
here = os.path.dirname(os.path.abspath(__file__)); code, out = map(os.path.abspath, sys.argv[1:3])
os.chdir(code); sys.path.insert(0, code)
import answer as bot

LOOK = """너는 공지 챗봇의 답을 공지 원문과 견주는 검사원이야. [답]은 틀렸을 수 있으니 믿지 말고 [공지]를 직접 읽어.
1) 먼저 "[메모]"라고 쓰고, 질문이 물은 것마다 한 줄씩 적어: 물은 것 / 공지에 적힌 문장 그대로 (바로 위아래 줄과 ※, "단," 예외까지) / 맞음, 다름, 빠짐. 날짜는 기간 안인지 하나씩 비교하고, 계산은 처음부터 다시 해.
2) 사실이 다르거나, 물은 것의 답이 빠졌거나, 결론을 바꾸는 예외가 빠졌을 때만 고쳐. 말투나 순서, 덜 중요한 설명은 고치지 마.
3) 고칠 것이 없으면 마지막 줄에 "[맞음]"만 써. 고칠 것이 있으면 "[답]"이라고 쓰고 고친 답 전체를 짧은 존댓말로 쓴 다음, 마지막 줄에 "출처: 1, 3"처럼 공지 번호를 써."""

rows = json.load(open(os.path.join(here, "look_in.json"), encoding="utf-8"))
done = json.load(open(out, encoding="utf-8")) if os.path.exists(out) else []
have = {(r["id"], r["v"]) for r in done if "raw" in r}
bad = 0
for r in rows:
    todo = [v for v in "VW" if (r["id"], v) not in have]
    if not todo:
        continue
    p = bot.Prompt(r["question"], None, bot.now_kst())
    urls = [n["url"] for n in p.notices]
    used = [urls.index(u) for u in r["urls"] if u in urls]
    for v in todo:
        t = time.time()
        notices = "\n\n".join(p.fuller(i) for i in used) + f"\n\n{p.ask}" if v == "V" else p.text
        row = {"id": r["id"], "v": v, "right": r["right"], "used": [i + 1 for i in used]}
        try:
            g = bot.client.interactions.create(model=bot.MAIN, system_instruction=LOOK, input=f"{notices}\n\n[답]\n{r['answer']}",
                                               generation_config={"thinking_level": "low"}, store=False, timeout=30)
            row.update(raw=g.output_text.strip(), input=g.usage.total_input_tokens, output=g.usage.total_output_tokens); bad = 0
        except Exception as e:
            row["error"] = type(e).__name__ + " " + " ".join(re.findall(r"PerDay|PerMinute", str(e))[:1]); bad += 1
        row["sec"] = round(time.time() - t, 2); done.append(row)
        json.dump(done, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(row["id"], v, row["sec"], row.get("error", ""), flush=True)
        if bad >= 3:
            sys.exit("오류가 이어져서 멈춤")
        time.sleep(4)
