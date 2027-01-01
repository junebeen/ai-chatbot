"""속도 실험 실행: .env의 첫 번째 GEMINI_API_KEY(사이트 주인 키)를 환경 변수로만 넘긴다. 키는 출력하지 않는다.
쓰는 법: python go.py <.env 경로> <speedtest.py에 줄 것들...>"""
import os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
keys = [l.split("=", 1)[1].strip().strip("\"'") for l in open(sys.argv[1], encoding="utf-8-sig") if l.strip().startswith("GEMINI_API_KEY")]
print("키 줄 수:", len(keys), "- 첫 번째 것을 써요")
env = {**os.environ, "GEMINI_API_KEY": keys[0], "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
sys.exit(subprocess.run([sys.executable, os.path.join(here, "speedtest.py"), *sys.argv[2:]], env=env).returncode)
