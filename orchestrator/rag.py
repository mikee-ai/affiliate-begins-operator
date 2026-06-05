"""
RAG over the per-module playbook (and transcripts when available).

`build()` walks two sources, in priority order, and indexes whichever it finds:
  1. `<project>/transcripts/*.json` — full Whisper transcripts (best fidelity)
  2. `<project>/knowledge/playbook/module_*.md` — curated per-module SOPs
     (what ships in the public download)
  3. `<project>/knowledge/MASTER_PLAYBOOK.md` — high-level overview

`retrieve(query, module=None, top_k=8)` returns ordered chunks for the agent's
system prompt. If `module="07"` is passed, results are filtered to that module
first (then fall back to global).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

ROOT = Path(__file__).resolve().parents[1]
TRANSCRIPTS_DIR = ROOT / "transcripts"
PLAYBOOK_DIR    = ROOT / "knowledge" / "playbook"
MASTER_PLAYBOOK = ROOT / "knowledge" / "MASTER_PLAYBOOK.md"
DB_PATH         = ROOT / "knowledge" / "chromadb"
COLLECTION      = "affiliate_begins"

EMBED = SentenceTransformerEmbeddingFunction(model_name="BAAI/bge-small-en-v1.5")

_MOD_RE         = re.compile(r"^(\d{2})-")        # transcript filename prefix
_MOD_MD_RE      = re.compile(r"module_(\d{2})\.md$")

def _client() -> chromadb.PersistentClient:
    DB_PATH.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(DB_PATH))

def _chunks(text: str, target_words: int = 400, overlap: int = 60) -> list[str]:
    words = text.split()
    out: list[str] = []
    i = 0
    while i < len(words):
        out.append(" ".join(words[i : i + target_words]))
        i += target_words - overlap
    return out

def _gather_documents() -> list[dict]:
    """Yield {id, text, meta} dicts from whichever sources exist."""
    docs: list[dict] = []

    # Source 1: raw transcripts (highest fidelity)
    if TRANSCRIPTS_DIR.exists():
        for jf in sorted(TRANSCRIPTS_DIR.glob("*.json")):
            data = json.loads(jf.read_text())
            stem = data["stem"]
            module_name, _, lesson = stem.partition("__")
            mod_num = (_MOD_RE.match(module_name) or [None, "00"])[1]
            for idx, chunk in enumerate(_chunks(data.get("text", ""))):
                docs.append({
                    "id":   f"transcript:{stem}#{idx}",
                    "text": chunk,
                    "meta": {"source": "transcript", "module": mod_num,
                             "module_name": module_name, "lesson": lesson,
                             "chunk": idx},
                })

    # Source 2: playbook .md files (ships in the public download)
    if PLAYBOOK_DIR.exists():
        for md in sorted(PLAYBOOK_DIR.glob("module_*.md")):
            m = _MOD_MD_RE.search(md.name)
            mod_num = m.group(1) if m else "00"
            text = md.read_text()
            for idx, chunk in enumerate(_chunks(text)):
                docs.append({
                    "id":   f"playbook:{md.stem}#{idx}",
                    "text": chunk,
                    "meta": {"source": "playbook", "module": mod_num,
                             "lesson": md.stem, "chunk": idx},
                })

    # Source 3: master playbook (high-level)
    if MASTER_PLAYBOOK.exists():
        text = MASTER_PLAYBOOK.read_text()
        for idx, chunk in enumerate(_chunks(text)):
            docs.append({
                "id":   f"master:#{idx}",
                "text": chunk,
                "meta": {"source": "master", "module": "00",
                         "lesson": "master", "chunk": idx},
            })

    return docs

def build() -> None:
    client = _client()
    if COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION)
    col = client.create_collection(COLLECTION, embedding_function=EMBED,
                                   metadata={"hnsw:space": "cosine"})

    docs = _gather_documents()
    if not docs:
        print("WARN: no knowledge sources found in either "
              f"{TRANSCRIPTS_DIR} or {PLAYBOOK_DIR}")
        return

    ids   = [d["id"]   for d in docs]
    texts = [d["text"] for d in docs]
    metas = [d["meta"] for d in docs]
    col.add(ids=ids, documents=texts, metadatas=metas)

    sources = {d["meta"]["source"] for d in docs}
    print(f"indexed {len(docs)} chunks "
          f"from {sum(1 for d in docs)//max(len(sources),1)}+ files "
          f"({', '.join(sorted(sources))})")

def retrieve(query: str, module: str | None = None, top_k: int = 8) -> list[dict]:
    client = _client()
    try:
        col = client.get_collection(COLLECTION, embedding_function=EMBED)
    except Exception:
        return []
    where = {"module": module} if module else None
    res = col.query(query_texts=[query], n_results=top_k, where=where)
    out = []
    for doc, meta, dist in zip(res["documents"][0],
                               res["metadatas"][0],
                               res["distances"][0]):
        out.append({
            "module": meta.get("module"),
            "lesson": meta.get("lesson"),
            "source": meta.get("source"),
            "t":      meta.get("chunk", 0) * 60,
            "text":   doc,
            "score":  1 - dist,
        })
    return out

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        build()
    else:
        for c in retrieve(" ".join(sys.argv[1:]) or "facebook campaign structure"):
            print(f"[m{c['module']} {c['source']:>9s} · {c['lesson'][:40]}] "
                  f"{c['score']:.2f}  {c['text'][:200]}…")
