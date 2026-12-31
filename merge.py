# 4단계: 새로 가져온 공지를 전에 있던 공지와 비교해서 합치기
import os
from bodycrawl import IMAGE_TEXT, image_done

# 이미지 글자 파일을 지우면 imageread.py가 다시 읽어
def forget_image(id):
    if image_done(id):
        os.remove(IMAGE_TEXT + id + ".txt")

# 돌려주는 값: (합친 공지, "새 공지"나 "바뀐 공지"나 "")
def merge(new, old):
    if not old:
        return new, "새 공지"
    new["url"] = old["url"]
    same_files = new["files"] == old["files"]
    same_image = new["has_image"] == old["has_image"] and old.get("image_mark", new["image_mark"]) == new["image_mark"]
    changed = not (same_files and same_image) or any(new[k] != old[k] for k in ("title", "date", "dept", "body"))
    # 안 바뀐 첨부와 이미지는 전에 읽은 글자를 그대로 쓰기
    if same_files:
        new.update({k: old[k] for k in ("file_text", "file_failed") if k in old})
    if same_image:
        new.update({k: old[k] for k in ("image_text", "image_missing") if k in old})
    else:
        forget_image(new["id"])
    return new, "바뀐 공지" if changed else ""
