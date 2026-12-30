# 공지 업데이트: 이 파일 하나만 실행하면 아래 단계를 순서대로 해. (python update.py)
# 단계를 더하거나 빼고 싶으면 STEPS만 고치기. 단계마다 새로 생기거나 바뀐 공지만 처리해.
import json
import os
import subprocess
import sys
from dotenv import load_dotenv

STEPS = [
    ("collect.py", "새 공지와 바뀐 공지 가져오기"),
    ("fileread.py", "첨부파일 글자 읽기"),
    ("imageread.py", "이미지 글자 읽기"),
    ("cards.py", "일정 카드 만들기"),
    ("embed.py", "검색용 숫자 만들기"),
]
FILES = ["data/data.json", "data/cards.json", "data/pieces.json", "data/vectors.json",
         "data/vector_marks.json", "data/image_missing.json"]

# 1. 결과가 멀쩡한지 확인하기. 문제가 있으면 이유, 없으면 ""
def problem(before):
    try:
        for name in FILES:
            with open(name, encoding="utf-8") as f:
                json.load(f)
        data = load_data()
    except (OSError, ValueError) as e:
        return "파일이 깨졌어: " + type(e).__name__
    if set(before) - set(data):
        return "있던 공지가 사라졌어"
    if any(not n["title"] or not n["date"] for n in data.values()):
        return "제목이나 날짜가 빈 공지가 있어"
    return ""

def load_data():
    with open("data/data.json", encoding="utf-8") as f:
        return {n["id"]: n for n in json.load(f)}

# 2. 몇 개가 새로 생기고 바뀌었는지 한 줄로 쓰기
def summary(before, after):
    keys = ("title", "date", "dept", "body", "files", "image_text", "file_text")
    new = [id for id in after if id not in before]
    changed = [id for id in after if id in before and any(after[id].get(k) != before[id].get(k) for k in keys)]
    return f"공지 자동 업데이트: 새 공지 {len(new)}개, 바뀐 공지 {len(changed)}개"

def main():
    load_dotenv()
    if not os.getenv("GEMINI_API_KEY"):
        sys.exit("GEMINI_API_KEY가 없어. GitHub에서는 Settings > Secrets and variables > Actions에 넣기")
    before = load_data()
    backup = {}
    for name in FILES:
        with open(name, "rb") as f:
            backup[name] = f.read()

    # 3. 단계대로 실행하기. 공지를 못 가져오면 멈추고, 다른 단계가 실패하면 다음에 이어서 하게 두기
    failed = []
    for file, what in STEPS:
        print("\n==", what, "(" + file + ")", flush=True)
        if subprocess.run([sys.executable, file]).returncode != 0:
            failed.append(what)
            if file == "collect.py":
                break

    # 4. 결과가 이상하면 원래 파일로 되돌리기
    wrong = problem(before)
    if wrong:
        for name, raw in backup.items():
            with open(name, "wb") as f:
                f.write(raw)
        sys.exit("되돌렸어: " + wrong)

    message = summary(before, load_data())
    print("\n" + message)
    # GitHub에서 돌 때는 이 한 줄을 커밋 이름으로 쓰기
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write("message=" + message + "\n")
    if failed:
        sys.exit("실패한 단계: " + ", ".join(failed) + " (다시 실행하면 이어서 해)")

if __name__ == "__main__":
    main()
