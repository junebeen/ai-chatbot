import time
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from answer import answer

# 1. 창구 만들기
app = FastAPI(title="KAU 공지 챗봇 API", strict_content_type=False)  # JSON이라는 표시를 빼먹고 보내도 받아 주기
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# 2. 주문서 양식: {"question": "..."} (1~500글자)
class Order(BaseModel):
    question: str = Field(min_length=1, max_length=500)

# 3. 서버가 살아 있는지 보는 주소
@app.get("/")
def home():
    return {"status": "ok"}

# 4. 질문을 받으면 답을 돌려주는 주소
# 모양은 OT 자료에 나온 그대로: sources는 공지 주소만 담은 목록, gen_time은 1000분의 1초(ms)
@app.post("/api/chat")
@app.post("/ask")
def ask(order: Order):
    start = time.time()
    for i in range(2):  # 실패하면 한 번만 더 해보기
        try:
            result = answer(order.question)
            return {
                "answer": result["answer"],
                "sources": [s["url"] for s in result["sources"]],
                "gen_time": round((time.time() - start) * 1000),
            }
        except Exception as e:
            print("답변 실패:", type(e).__name__)
    # 답을 못 만들었으면 답인 척하지 말고 오류라고 정확히 알려주기
    raise HTTPException(status_code=503, detail="지금은 답을 만들 수 없어요. 잠시 뒤에 다시 물어봐 주세요.")
