"""data 테이블 content를 Gemini로 임베딩해서 저장용 SQL을 만든다.

사용법:
    python embed.py rows.json > update.sql

rows.json 형식: [{"id": 1, "content": "..."}, ...]
GEMINI_API_KEY는 환경변수나 같은 폴더의 .env 파일에서 읽는다.
"""

import json
import math
import os
import sys
import urllib.request
from pathlib import Path

MODEL = "gemini-embedding-001"
DIM = 768  # data.embedding 컬럼 크기와 같아야 함


def load_key():
    key = os.environ.get("GEMINI_API_KEY")
    env = Path(__file__).with_name(".env")
    if not key and env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "GEMINI_API_KEY":
                key = value.strip().strip('"').strip("'")
    if not key:
        sys.exit("GEMINI_API_KEY가 없습니다. .env 파일에 GEMINI_API_KEY=... 를 넣어 주세요.")
    return key


def embed(texts, key, task="RETRIEVAL_DOCUMENT"):
    body = {
        "requests": [
            {
                "model": f"models/{MODEL}",
                "content": {"parts": [{"text": t}]},
                "taskType": task,
                "outputDimensionality": DIM,
            }
            for t in texts
        ]
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:batchEmbedContents",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    with urllib.request.urlopen(req) as res:
        vectors = [e["values"] for e in json.load(res)["embeddings"]]
    # 3072보다 작은 차원은 정규화해서 쓰는 게 권장됨
    return [[v / math.sqrt(sum(x * x for x in vec)) for v in vec] for vec in vectors]


def main():
    rows = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    vectors = embed([r["content"] for r in rows], load_key())
    for r, vec in zip(rows, vectors):
        literal = "[" + ",".join(f"{x:.7f}" for x in vec) + "]"
        print(f"update public.data set embedding = '{literal}' where id = {int(r['id'])};")


if __name__ == "__main__":
    main()
