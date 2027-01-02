# 답을 화면에서 읽기 쉽게 꾸미기 (사이트에서만 써. 내용은 그대로 두고 모양만 바꿔. AI 안 부름)
import re

DATE = r"(?:\d{4}\. ?)?\d{1,2}\. ?\d{1,2}\.(?: ?\([월화수목금토일]\))?|(?:\d{4}년 ?)?\d{1,2}월 ?\d{1,2}일(?: ?\([월화수목금토일]\)| ?[월화수목금토일]요일)?"
CLOCK = r"(?: ?(?:오전|오후|낮|밤))? ?\d{1,2}(?::\d{2}|시(?: ?\d{1,2}분)?)"
WHEN = rf"(?:{DATE})(?:{CLOCK})?"
SPAN = re.compile(rf"(?:{WHEN}|~ ?(?={WHEN}))(?:(?:{WHEN})?)(?: ?~ ?(?:{WHEN}|{CLOCK}))?")
LABEL = r"(?:대상|마감일|마감|시작일|기간|신청 ?기간|방법|신청 ?방법|문의처?|장소|일시|시간|금액|조건|제출처|주의 ?사항)"

# 1. "2027. 1. 11.(월)"을 "1월 11일(월)"로. 연도는 올해가 아닐 때만, 그리고 기간의 앞쪽에만 쓰기
def dates(line, year):
    def change(m):
        y, month, day, week = m[1], m[2], m[3], m[4] or ""
        # 기간의 뒤쪽은 앞쪽과 해가 다를 때만 연도를 쓰기 (2026년 12월 8일 ~ 2027년 1월 4일)
        show = "" if not y or int(y) == (change.last or year) else f"{y}년 "
        if y:
            change.last = int(y) if line[m.end():m.end() + 14].find("~") >= 0 else 0
        return f"{show}{int(month)}월 {int(day)}일{week}"
    change.last = 0
    line = re.sub(r"(?<![\d.])(?:(20\d\d)\. ?)?(1[0-2]|0?[1-9])\. ?(3[01]|[12]\d|0?[1-9])\.(?!\d) ?(\([월화수목금토일]\))?", change, line)
    return re.sub(rf"((?:^|: ?|\()\s*)~ ?({WHEN})(?:까지)?", r"\1\2까지", line)  # "마감: ~ 1월 10일"은 "1월 10일까지"로

# 2. 목록 한 줄: 이름은 굵게, 대상과 마감일은 그 아랫줄에
def item(line):
    space, body = re.match(r"(\s*)[-*•]\s+(.*)", line).groups()
    if body.startswith("**"):
        return [f"{space}- {body}"]
    parts = [p.strip() for p in body.split(" | ")]
    inside = re.fullmatch(rf"(.+?) ?\(({LABEL} ?:.*)\)", body)
    if inside and len(parts) == 1:
        parts = [inside[1]] + re.split(rf", ?(?={LABEL} ?:)", inside[2])
    if len(parts) > 1:
        parts[1:] = sorted(parts[1:], key=lambda p: not re.match("마감|기간|일시", p))  # 마감일이 제일 먼저 보이게
        return [f"{space}- **{parts[0].rstrip(':')}**"] + [f"{space}    - {p}" for p in parts[1:]]
    tail = re.fullmatch(r"(.{2,80}?) \(((?:[^():]|\([^()]*\))*: (?:[^()]|\([^()]*\))*)\)", body)  # "이름 (예선 제출: 1월 10일(일)까지)"
    if tail and ":" not in tail[1]:
        return [f"{space}- **{tail[1]}**", f"{space}    - {tail[2]}"]
    name = re.fullmatch(r"([^:]{1,60}?) ?: +(.+)", body)
    if name and name[1].count("(") == name[1].count(")") and not re.search(r"\d$", name[1]):
        return [f"{space}- **{name[1]}**: {name[2]}"]
    return [f"{space}- {body}"]

# 3. 문장이 여러 개 붙어 있으면 한 문장씩 띄우고, 날짜는 굵게
def prose(line):
    found = re.split(r"(?<=[다요]\.) +(?=\S)", line) if len(line) > 70 else [line]
    if "**" not in line:
        found = [SPAN.sub(lambda m: f"**{m[0].strip()}**" + (" " if m[0].endswith(" ") else ""), s) for s in found]
    return "\n\n".join(found)

# 4. "- 기간: ..."처럼 항목 이름이 있는 줄은 그림을 붙이고, 중요한 것(기간)부터 쓰기
ICONS = [("기간|일정|일시|마감|시작|시간|날짜", "📅"), ("대상|자격|조건", "👤"), ("방법|절차|경로|메뉴", "📝"), ("서류|제출", "📎"),
         ("장소|제출처|위치", "📍"), ("금액|비용|지원|혜택|상금", "💰"), ("문의|연락", "📞"), ("주의|유의|불이익|참고", "⚠️")]

def label_of(line):
    found = re.fullmatch(r"- \*\*([^*]{1,20})\*\*: (.+)", line)
    if not found:
        return None
    for rank, (words, icon) in enumerate(ICONS):
        if re.match(rf"(?:신청|접수|제출|지원|모집|운영)? ?(?:{words})", found[1]):
            return rank, icon, found[1], found[2]
    return None

# 항목 줄이 이어진 덩어리를 한 번에 꾸미기. 주의사항은 접어 둘 것(more)으로 따로 모으기
def labels(block, more, fold):
    found = [label_of(line) for line in block]
    if len(block) < 2 or not all(found):
        return block
    lines = []
    for rank, icon, name, value in sorted(found, key=lambda f: f[0]):
        if icon == "⚠️" and fold:
            more += [f"- {one}" for one in re.split(r"(?<=[다요]\.) +", value)]
        else:
            lines += [f"{icon} **{name}**  ", value, ""]
    return lines

# "· 이름"으로 시작하는 줄도 목록으로 읽기. "**제출만 남은 것** · 가 · 나"처럼 제목 뒤에 이어 쓴 것은 한 줄에 하나씩 나누기
def dots(text):
    text = re.sub(r"(?m)^(\*\*[^*\n]+\*\*:?) +[·ㆍ•] +(.+)$", lambda m: m[1] + "".join(f"\n- {one}" for one in re.split(r" +[·ㆍ•] +", m[2])), text)
    return re.sub(r"(?m)^(\s*)[·ㆍ] *(?=\S)", r"\1- ", text)

# 5. 줄마다 꾸미기: 목록, 작은 제목, 보통 문장. 목록 앞뒤에는 빈 줄 하나 넣기
def decorate(text, year):
    lines, was_item = [], False
    for line in dots(text).split("\n"):
        line = dates(line.rstrip(), year)
        is_item = bool(re.match(r"\s*[-*•]\s+\S", line))
        if was_item != is_item and lines and lines[-1]:
            lines.append("")
        if is_item:
            lines += item(line)
        elif re.fullmatch(r"\d{1,2}\. .{1,60}|\[.{1,40}\]", line):  # "1. 졸업인증제 서류", "[제출만 남은 것]"은 작은 제목으로
            lines.append(f"##### {line.strip('[]')}")
        elif line:
            lines.append(prose(line))
        elif lines and lines[-1]:
            lines.append("")
        was_item = is_item
    return lines

# 6. 이어진 목록끼리 묶어서 그림 붙이기: (보여 줄 줄, 접어 둘 줄)
def group_items(lines):
    fold = not any(line.startswith("#####") for line in lines)  # 작은 제목이 있으면 주의사항이 어느 것의 것인지 헷갈리니까 접지 않기
    shown, more, block = [], [], []
    for line in lines + [""]:
        if line.startswith("- ") or (block and line.startswith("    ")):
            block.append(line)
        else:
            shown += labels(block, more, fold) + [line]
            block = []
    return shown, more

# 내용 없이 시작하는 첫 줄 ("휴학 신청에 대한 안내는 다음과 같습니다.")
EMPTY = re.compile(r"[^.\d]{0,40}(?:안내|내용|정보|사항|일정|방법)[은는이가]? ?(?:다음|아래)과 같(?:습니다|아요)[.:]?")

# 돌려주는 것: (보여 줄 글, 접어 둘 글)
def readable(text, year):
    shown, more = group_items(decorate(text, year))
    if EMPTY.fullmatch(shown[0]) and (more or any(line.startswith("📅") for line in shown)):
        shown = shown[1:]
    return mark("\n".join(shown)), mark("\n".join(more))

# 글자가 마크다운 기호로 잘못 읽히지 않게 하기
def mark(text):
    text = re.sub(r"(?<!\\)~", r"\~", re.sub(r"\n{3,}", "\n\n", text).strip())  # "~"가 취소선으로 바뀌지 않게
    return re.sub(r"\)\*\*(?=[가-힣])", ")\u2060**", text)  # "**10일(수)**부터"는 그대로 두면 별표가 보여서, 안 보이는 글자를 하나 넣기
