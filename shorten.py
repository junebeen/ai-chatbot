import re
from facts import facts_of
from search import cut, weight

# AI에게 보낼 글 줄이기: 긴 공지는 질문과 관련 있는 부분만 골라 보내기
# (무료 한도가 1분에 25만 토큰이라, 질문 10개가 연달아 와도 넘지 않게. 짧은 공지는 그대로 다 보내기)

FRONT = 3            # 앞의 3개 공지는 넉넉하게
LONG, SHORT = 5000, 1400  # 앞의 공지와 그 뒤 공지의 본문(이미지 글자 포함)에서 보낼 글자 수
FILE = 6000          # 1등 공지의 첨부에서 보낼 글자 수 (나머지 공지는 SHORT만큼)
SIZE = 300           # 글을 이만큼씩 잘라서 고르기
GAP = "(중간 줄임)"

# 1. 여러 개를 찾는 질문인지 ("뭐 있어?", "지금 신청할 수 있는 동아리 있어?")
# 그중에서 아직 열려 있는 것을 찾는 질문이면, 검색에 안 나온 공지까지 모두 보내기 (이 칸이 글의 3분의 1이나 차지해서 꼭 필요할 때만)
NOW = r"지금|현재|요즘|아직|앞으로|이제|곧|올해|이번|남은|남았|마감|오늘|now|current|open|available|upcoming"
MANY = (r"뭐 ?(?:가 ?)?(?:있|남)|뭐뭐|어떤 ?(?:게|것|거)|목록|추천|what|which|list|any |일정|"
        r"(?:있는|가능한|되는|하는|만한|남은|할(?! ?수 있)|열린) ?[가-힣 ]{0,14}(?:있어|있나|있을까|없어|알려|추천|보여|뭐)")
def many(question):
    return bool(re.search(MANY, question.lower()))

def many_open(question):
    return many(question) and bool(re.search(NOW, question.lower()))

# 2. 글을 300글자쯤 되는 덩어리로 자르기 (줄 가운데는 되도록 자르지 않기)
def chunks(text):
    found, now = [], ""
    for line in text.split("\n"):
        while len(line) > SIZE * 2:  # 줄바꿈 없이 아주 긴 줄은 빈칸에서 자르기
            at = line.rfind(" ", SIZE // 2, SIZE) + 1 or SIZE
            found.append((now + line[:at]))
            line, now = line[at:], ""
        if now and len(now) + len(line) > SIZE:
            found.append(now)
            now = ""
        now += line + "\n"
    return found + [now]

# 3. 질문과 많이 겹치는 덩어리부터 골라서, 원래 순서대로 다시 붙이기
# (맨 앞은 늘 보내고, 고른 덩어리의 바로 앞뒤도 조금 더 쳐 주기: 표의 제목 줄이나 이어지는 내용이 있을 수 있어)
def best_parts(text, words, most):
    if len(text) <= most:
        return text
    parts = chunks(text)
    own = [sum(weight(p) for p in words & cut(part)) for part in parts]
    score = [own[i] + 0.4 * max(own[i - 1] if i else 0, own[i + 1] if i + 1 < len(own) else 0) for i in range(len(own))]
    keep, size = {0}, len(parts[0])
    for i in sorted(range(1, len(parts)), key=lambda i: -score[i]):
        if size + len(parts[i]) <= most:
            keep.add(i)
            size += len(parts[i])
    text, last = "", -1
    for i in sorted(keep):
        text += ("" if i == last + 1 else GAP + "\n") + parts[i]
        last = i
    return text.rstrip("\n") + ("" if last == len(parts) - 1 else "\n" + GAP)

# 4. 몇 번째 공지인지에 따라 (front: 앞에서 몇 개를 넉넉하게 보낼지) 본문, 이미지 글자, 첨부를 줄인 공지를 돌려주기 (원래 공지는 그대로 두기)
def shorten(n, i, question, front=FRONT):
    words = cut(question)
    most = LONG if i <= front else SHORT
    body, image = n["body"], n.get("image_text", "")
    if len(body) + len(image) > most:
        half = most // 2
        room = max(half, most - len(image))
        body = best_parts(body, words, room)
        image = best_parts(image, words, most - min(len(body), room))
    file = n.get("file_part", "")
    first = 1500  # 첨부는 점수가 높은 조각부터 붙어 있으니까 첫 조각은 그대로
    limit = FILE if i == 1 and front else SHORT
    if len(file) > limit:
        file = file[:first] + "\n" + best_parts(file[first:], words, limit - first)
    return {**n, "body": body, "image_text": image, "file_part": file}

# 5. 답을 고쳐 쓸 때 보낼 공지 번호 고르기: 답에 쓴 것 + 앞의 3개 + 답에 나온 날짜, 금액 등이 적힌 것
# (출처에 빠뜨린 공지의 내용이 맞을 수도 있어서, 그 공지도 같이 보여 줘야 고칠 수 있어)
def needed(answer, used, texts):
    keep = {i for i in range(len(texts)) if i < FRONT or i in used}
    mine, known = facts_of(answer), facts_of("\n".join(texts[i] for i in used if i < len(texts)))
    for i, text in enumerate(texts):
        if i not in keep:
            here = facts_of(text)
            if any((mine[key] - known[key]) & here[key] for key in mine):
                keep.add(i)
    return sorted(keep)
