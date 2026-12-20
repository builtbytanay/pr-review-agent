"""Local lexical vector retrieval: feature-hashed word counts, not a neural model."""
import json
import math
import re
import zlib
from collections import Counter

STOP = {"the", "and", "for", "with", "that", "this", "how", "can", "please", "your", "from"}


def embed(text):
    counts = Counter(token for token in re.findall(r"\w+", text.lower())
                     if len(token) > 2 and token not in STOP)
    vector = [0.0] * 256
    for token, count in counts.items():
        vector[zlib.crc32(token.encode()) % 256] += count
    norm = math.sqrt(sum(value * value for value in vector)) or 1
    return [value / norm for value in vector]


def add(db, doc_id, title, text):
    db.execute("INSERT OR REPLACE INTO documents VALUES (?,?,?,?)",
               (doc_id, title, text, json.dumps(embed(title + " " + text))))


def search(db, query, limit=3):
    vector = embed(query)
    matches = []
    for doc in db.execute("SELECT * FROM documents"):
        score = sum(a * b for a, b in zip(vector, json.loads(doc["vector"])))
        if score >= .08:
            matches.append({"id": doc["id"], "title": doc["title"], "text": doc["text"][:6000],
                            "score": round(score, 4)})
    return sorted(matches, key=lambda item: item["score"], reverse=True)[:limit]
