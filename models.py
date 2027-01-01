# AI 모델 이름 모음. 모델을 바꿀 때는 여기만 고치기
import re

MAIN = "gemini-3.5-flash-lite"    # 답하기, 카드 만들기, 첨부와 이미지 읽기
BACKUP = "gemini-3.1-flash-lite"  # MAIN이 바쁠 때 대신 쓰기

# 검색용 숫자 만들기. 이 둘을 바꾸면 data/vectors.json, vector_marks.json, pieces.json을 지우고 embed.py를 다시 돌려야 해
EMBED = "gemini-embedding-2"
EMBED_SIZE = 768

# 하루 사용량을 다 썼다는 오류인지 ("PerDay" 또는 "500 requests per day")
def day_limit(error):
    return bool(re.search(r"per ?day", str(error), re.I))
