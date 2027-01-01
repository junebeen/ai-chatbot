import re
from facts import facts_of, group, month_day, row_text, status

# 답에서 빠진 일정을 코드가 채우기 (AI는 목록이 길면 몇 개를 빠뜨릴 때가 있어)

TODO = ("신청", "제출", "납부")  # 마감이 있는 일들
MOST = 12  # 채워 넣는 일정은 12개까지

# 특정한 주제가 아니라 일정 전체를 묻는 말들. 이것들을 빼고 남는 말이 있으면 그 주제만 묻는 질문이야
COMMON = (r"끝나는|끝나|시작하는|시작되는|시작|초에?|중순|말에?|학사|일정|\d+|월|일|쯤|경|부터|까지|사이|안에|오늘|내일|모레|이번|다음|주에?|달|학교|마감|신청|제출|되는|하는|있는|"
          r"챙겨야|내야|해야|학생이|할|거|것|게|뭐|뭐가|무엇|있어|있나|있을까|있지|알려|줘|주세요|요|다|전부|모두|나|이나|이랑|랑|에|은|는|이|가|을|를|[^가-힣a-zA-Z]")

# "교내"라고 물으면 다른 기관의 공지는 빼기
def wrong_owner(question, card):
    return card["owner"] == "외부" and bool(re.search("교내|우리 ?학교", question))

def broad(question):
    return not re.sub(COMMON, "", question)

# 학생이 챙겨 볼 일정인지: 학생이 하는 일이거나, 학교가 알려 주는 결과 발표
def for_student(r):
    return r["actor"] in ("", "학생") or (r["actor"] == "학교" and (r["kind"] == "발표" or bool(re.search("발표|결과|통보", r["what"]))))

# 1. 물은 기간에 시작하거나 끝나는 일정 고르기: [(공지, 일정)]
# ("마감"이나 "까지"를 물으면 끝나는 것만, "시작"을 물으면 시작하는 것만. 수업 기간은 수업을 물을 때만)
def rows_between(question, days, notices, card_of):
    ends, starts = re.search("마감|까지|끝나", question), re.search("시작", question)
    names = ("end",) if ends and not starts else ("start",) if starts and not ends else ("start", "end")
    found = []
    for n in notices:
        for r in card_of(n)["rows"]:
            inside = any(r[name] and days[0] <= r[name] <= days[1] for name in names)
            lesson = r["kind"] == "수업" and not re.search("수업|강의|계절", question)
            if inside and not lesson and for_student(r):
                found.append((n, r))
    # 60개가 넘으면 우리 학교 일, 학생이 직접 하는 일, 마감이 있는 일부터 남기고 날짜대로 쓰기
    found.sort(key=lambda x: (card_of(x[0])["owner"] == "외부", x[1]["actor"] == "학교", x[1]["kind"] not in TODO))
    return sorted(found[:60], key=lambda x: x[1]["end"] or x[1]["start"])

# 2. "지금 공모전 뭐 있어?"처럼 물으면, 제목에 그 주제가 있고 아직 할 일이 남은 공지 고르기
def rows_open(question, notices, card_of, now):
    if not re.search("지금|현재|요즘|아직|앞으로", question) or not re.search("뭐|있|알려|추천|목록", question):
        return []
    topics = [w for w in re.findall("[가-힣]{3,}", question) if w[:3] in ("공모전", "장학금", "경진대", "동아리", "봉사활", "멘토링")]
    if re.search("대회|공모전", question):  # 둘은 같은 뜻으로 쓰는 말
        topics += ["대회", "공모전"]
    found = []
    for n in notices:
        if any(w[:3] in n["title"] for w in topics) and not wrong_owner(question, card_of(n)):
            left = [r for r in card_of(n)["rows"] if r["kind"] in TODO and r["actor"] in ("", "학생") and group(status(r, now)) != "마감"]
            left.sort(key=lambda r: r["kind"] != "신청")  # 아직 신청할 수 있으면 그것부터
            found += [(n, r) for r in left[:1]]
    return found

def pairs(text):
    text = re.sub(r"[^가-힣a-zA-Z0-9]", "", text)
    return {text[i:i + 2] for i in range(len(text) - 1)}

# 이름이 많이(60% 넘게) 겹치는지. "공과대학 융합전공"과 "AI융합대학 융합전공"은 다른 것으로 봐야 해서 절반보다 높게 잡았어
def same_name(name, text):
    name = re.sub(r"20\d\d학년도|\d학기|학부생|재학생|신청|제출|접수|안내|기간|승인자|결과|발표|통보", "", name) or name
    return len(pairs(name) & pairs(text)) > len(pairs(name)) * 0.6

# 3. 이 일정이 답에 이미 있는지: 같은 날짜가 있는 줄에 일정 이름이 많이 겹치면 있는 것으로 보기
# (신청, 제출, 납부는 일정 이름 대신 공지 제목으로 쓴 줄도 이미 말한 것으로 보기)
def told(text, n, r):
    days = {month_day(r["end"]), month_day(r["start"])} - {None}
    names = [r["what"]] + ([n["title"]] if r["kind"] in TODO else [])
    return any(days & facts_of(line)["dates"] and any(same_name(name, line) for name in names) for line in text.split("\n"))

# 일정 한 줄: 이름만 봐서는 무엇인지 모르면 공지 제목도 쓰기
def line_of(n, r, c, now):
    name, when = row_text(r, now).split(" → ")[0].split(": ", 1)
    if len(pairs(name) & pairs(n["title"])) <= len(pairs(name)) * 0.6:
        title = n["title"].strip()
        name += f" ({title[:40] + ('...' if len(title) > 40 else '')})"
    return f"- {name}: {when}" + (f" (외부: {c['host'] or '다른 기관'})" if c["owner"] == "외부" else "")

# 4. 빠진 일정을 답 뒤에 붙이기: (답, 새로 쓴 공지들)
def add_missing(text, picked, head, question, card_of, now):
    missing = []
    for n, r in picked:
        # 끝나는 것을 물으면 이미 끝난 것은 빼기
        if re.search("마감|끝나", question) and status(r, now) in ("마감", "끝남"):
            continue
        # 마감을 물으면 신청, 제출, 납부만. 다른 학교 수업의 자잘한 일정은 그걸 물을 때만
        if re.search("마감|신청|제출", question) and r["kind"] not in TODO:
            continue
        if "학점교류" in n["title"] and "학점교류" not in question:
            continue
        if wrong_owner(question, card_of(n)):
            continue
        line = line_of(n, r, card_of(n), now)
        if not told("\n".join([text] + [m[0] for m in missing]), n, r):
            missing.append((line, n, r))
    if not missing:
        return text, []
    # 너무 많으면 우리 학교 것부터 남기고, 순서는 날짜대로 그대로
    keep = sorted(missing, key=lambda m: "(외부: " in m[0])[:MOST]
    lines, added = [m[0] for m in missing if m in keep], [m[1] for m in missing if m in keep]
    if len(missing) > MOST:
        lines.append(f"\n이 밖에도 {len(missing) - MOST}개가 더 있어요. 기간을 좁혀서 물어보면 모두 보여 드릴게요.")
    if text.startswith("공지에서 찾지 못했어요"):
        return head + "\n" + "\n".join(lines), added
    # 채운 것이 있는데 "없어요"로 시작하면 앞뒤가 안 맞으니까, 채운 것을 앞에 쓰고 그 줄은 빼기
    # (채운 것이 제출만 남은 것이면 "새로 신청할 수 있는 것은 없어요"가 맞으니까 그대로 두기)
    first, _, rest = text.partition("\n")
    if re.search("찾지 못했|없어요|없습니다", first) and rest.strip() and not ("신청" in first and all(m[2]["kind"] != "신청" for m in missing)):
        return head + "\n" + "\n".join(lines) + "\n\n" + rest.strip(), added
    return text + "\n\n" + head + "\n" + "\n".join(lines), added
