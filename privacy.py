# 학생 개인정보가 챗봇에 들어가지 않게 막기 (첨부파일과 이미지에서 읽은 글자에 써)
import re

# 1. 파일 이름에 이런 말이 있으면 학생 이름과 학번이 든 파일이라서 안 읽기
PEOPLE = ["명단", "대상자", "합격자", "미통과자", "미복학자"]

def people_file(name):
    return any(word in name for word in PEOPLE)

# 읽어 둔 첨부 글자에서 명단 파일만 빼기 (졸업자, 미복학자 명단처럼 학생 정보가 든 파일)
def without_people(file_text):
    parts = file_text.split("\n\n[첨부: ")
    return "\n\n[첨부: ".join(p for p in parts if "명단" not in p.split("\n")[0])

# 2. 서로 다른 학번(20으로 시작하는 10자리, *로 가린 것도)이 3개 이상이면 명단으로 보고 글을 통째로 빼기
# (PDF는 학번과 이름이 다른 줄에 있을 때가 많아서, 학번 줄만 지우면 이름이 남아)
STUDENT_ID = re.compile(r"(?<!\d)20[0-3]\d[\d*]{6}(?![\d*])")

def hide_people(text):
    if len(set(STUDENT_ID.findall(text))) < 3:
        return hide_people_lines(text)
    print("학생 명단 같아서 안 넣음")
    return ""

# 3. 공지 본문은 통째로 빼면 안내까지 사라지니까, 학번이나 가린 이름(홍*동)이 든 줄만 지우기
MASKED_NAME = re.compile(r"(?<![가-힣\d*])[가-힣][*○◯〇]{1,2}[가-힣](?![가-힣*○◯〇])")

def hide_people_lines(text):
    lines = text.split("\n")
    bad = [line for line in lines if STUDENT_ID.search(line) or MASKED_NAME.search(line)]
    if len({x for line in bad for x in STUDENT_ID.findall(line) + MASKED_NAME.findall(line)}) < 3:
        return text
    return "\n".join(line for line in lines if line not in bad)
