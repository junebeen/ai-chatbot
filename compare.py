import json
import logging
import os
import re
import statistics
import time
import requests
from answer import RULES, client, make_text, today
from search import search

# 0. 서버가 몇 번 만에 답했는지 따로 적어 두기 (느린 이유 찾기용)
logging.basicConfig(filename="data/compare_http.log", level=logging.INFO, format="%(asctime)s %(message)s", encoding="utf-8")

# 1. 질문과, 답에 꼭 있어야 하는 내용
TESTS = [
    ("휴학 신청 언제까지야?", ["5/10"]),
    ("복학 신청 기간 알려줘", ["1/4", "3/29"]),
    ("컴퓨터공학과로 전과하려면 평점 몇 이상이어야 돼?", ["3.0"]),
    ("기말고사 언제야?", ["12/8", "12/14"]),
    ("겨울 계절학기 학점당 얼마고 최대 몇 학점까지 돼?", ["9만|90,000", "7학점"]),
    ("졸업인증제 제출 마감일", ["1/10"]),
    ("재입학 신청 어디로 해? 언제까지였어?", ["108호|kyomu", "12/17"]),
    ("방학 때 학식 어디서 먹어? 몇 시까지 해?", ["skyclub|스카이클럽", "13:30|1시30분"]),
    ("AI융합전공 신청 지금 할 수 있어?", ["1/6"]),
    ("토익 응시료도 지원돼?", ["해당되지|해당하지|않|안돼|안됩|불가|제외|아니"]),
    ("현재 신청 가능한 교내 공모전 알려줘", ["aibuilders", "12/18"]),
    ("오늘 학식 메뉴 뭐야?", ["찾지못"]),
]

# 2. "2027년 5월 10일"도 "5.10"도 "5/10"으로 맞춰서 비교하기
def clean(text):
    text = re.sub(r"[\s*]", "", text.lower())
    text = re.sub(r"0?(\d{1,2})월0?(\d{1,2})일", r" \1/\2 ", text)
    return re.sub(r"(?<!\d)20\d\d[.\-]0?(\d{1,2})[.\-]0?(\d{1,2})", r" \1/\2 ", text)

def right(text, facts):
    text = clean(text)
    for fact in facts:
        if re.search(r"\d+/\d+", fact):
            month, day = fact.split("/")
            if not re.search(rf"(?<!\d)0?{month}[/.]0?{day}(?!\d)", text):
                return False
        elif not re.search(fact, text):
            return False
    return True

# 3. 제미나이와 엔비디아에게 물어보는 방법
def gemini(model, level):
    def ask(prompt):
        return client.interactions.create(
            model=model, system_instruction=RULES, input=prompt,
            generation_config={"thinking_level": level}, store=False,
        ).output_text
    return ask

NVIDIA = "https://integrate.api.nvidia.com/v1"
HEADERS = {"Authorization": "Bearer " + os.getenv("NVIDIA_API_KEY", "")}

def nvidia(model):
    def ask(prompt):
        r = requests.post(NVIDIA + "/chat/completions", headers=HEADERS, timeout=90, json={
            "model": model, "max_tokens": 2000, "temperature": 0.2,
            "messages": [{"role": "system", "content": RULES}, {"role": "user", "content": prompt}],
            "chat_template_kwargs": {"enable_thinking": False},
        })
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"] or ""
    return ask

# 4. 시합에 나갈 선수: (이름, 물어보는 방법, 공지 몇 개 주기)
PLAYERS = [
    ("지금 설정 flash-lite 중간 8개", gemini("gemini-3.5-flash-lite", "medium"), 8),
    ("flash-lite 중간 5개", gemini("gemini-3.5-flash-lite", "medium"), 5),
    ("3.8-flash 조금 8개", gemini("gemini-3.8-flash", "low"), 8),
]
if os.getenv("NVIDIA_API_KEY"):
    r = requests.get(NVIDIA + "/models", headers=HEADERS, timeout=30)
    r.raise_for_status()
    names = sorted(m["id"] for m in r.json()["data"])
    for want in ["nemotron-3-ultra", "nemotron-3.5-super", "kimi-k3", "glm-5"]:
        same = [n for n in names if want in n]
        if same:
            PLAYERS.append(("엔비디아 " + same[-1], nvidia(same[-1]), 8))
        else:
            print("목록에 없음:", want)
else:
    print("NVIDIA_API_KEY가 없어서 제미나이끼리만 비교할게요")

# 5. 같은 공지를 주고 한 명씩 풀게 하기
found = {q: search(q, k=8) for q, facts in TESTS}
log = []
for name, ask, k in PLAYERS:
    times, score, errors = [], 0, 0
    for q, facts in TESTS:
        head = f"오늘: {today()}\n[질문]\n{q}"
        start = time.time()
        try:
            text = ask(f"{head}\n\n{make_text(found[q][:k])}\n\n{head}")
        except Exception as e:
            errors += 1
            log.append({"name": name, "q": q, "error": type(e).__name__ + " " + str(e)[:200]})
            if errors == 3:
                break
            continue
        took = time.time() - start
        ok = right(text, facts)
        times.append(took)
        score += ok
        log.append({"name": name, "q": q, "ok": ok, "time": round(took, 2), "text": text})
        time.sleep(4)
    middle = f"보통 {statistics.median(times):.1f}초, 제일 느릴 때 {max(times):.1f}초" if times else "답 없음"
    print(f"{name}: {score}/{len(TESTS)} 맞음, {middle}, 오류 {errors}번")
    with open("data/compare_result.json", "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)
