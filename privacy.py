# 학생 개인정보가 챗봇에 들어가지 않게 막기 (첨부파일과 이미지에서 읽은 글자에 써)
import re

# 1. 파일 이름에 이런 말이 있으면 학생 이름과 학번이 든 파일이라서 안 읽기
PEOPLE = ["명단", "대상자", "합격자", "미통과자", "미복학자"]

def people_file(name):
    return any(word in name for word in PEOPLE)

# 2. 학번(20으로 시작하는 숫자 10개)이 든 줄이 3줄 이상이면 명단으로 보고 그 줄들을 지우기
STUDENT_ID = re.compile(r"(?<!\d)20[0-3]\d{7}(?!\d)")

def hide_people(text):
    lines = text.split("\n")
    found = [line for line in lines if STUDENT_ID.search(line)]
    if len(found) < 3:
        return text
    return "\n".join(line for line in lines if not STUDENT_ID.search(line))
