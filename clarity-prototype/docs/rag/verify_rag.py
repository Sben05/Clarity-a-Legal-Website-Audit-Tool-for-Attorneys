"""Reproduce retrieval-to-prompt evidence without calling an external model.

From the repository root:
    .venv/bin/python docs/rag/verify_rag.py > docs/rag/evidence.json
"""

import asyncio
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from backend import analysis, specialists as sp
from backend.app import sample_sources
from backend.retrieval import Index, select


async def verify_mode(sources, shared):
    captured, selected, corpus_sizes = [], [], []

    async def capture(model, schema, prompt, provider="ollama", on_text=None, on_wait=None):
        captured.append(json.loads(prompt.split("BLOCKS:\n", 1)[1]))
        return schema.model_validate({"assessments": []})

    async def notify(*args):
        pass

    review = sp.SpecialistReview(["MA"], "proof-capture", "proof", notify, shared=shared)
    original_pick = review.pick

    def traced_pick(group, index):
        corpus_sizes.append(len(index.blocks))
        result = original_pick(group, index)
        selected.extend(result)
        return result

    review.pick = traced_pick
    with patch.object(analysis, "stream_call", capture):
        await review.analyze(sources)

    blocks = [b for source in sources for b in source.blocks]
    by_id = {b["id"]: b for b in blocks}
    sent = {p["block_id"] for batch in captured for p in batch}
    expected = {c["block"]["id"] for c in selected}
    assert captured and sent == expected, "Model input must equal retrieval output"
    assert all(p["text"] == by_id[p["block_id"]]["text"] for batch in captured for p in batch)
    assert len(sent) < corpus_sizes[0], "This demonstration must exclude corpus passages"
    lexical = [c for c in selected if all(r["via"] == "retrieval" for r in c["reasons"])]
    assert lexical, "BM25 must add passages beyond pattern/region rules"
    return {
        "shared_calls": shared,
        "sources": len(sources),
        "raw_passages": len(blocks),
        "unique_indexed_passages": corpus_sizes[0],
        "selected_passages": len(sent),
        "excluded_unique_passages": corpus_sizes[0] - len(sent),
        "captured_model_calls": len(captured),
        "selection_reason_counts": dict(Counter(r["via"] for c in selected for r in c["reasons"])),
        "prompt_ids_equal_selection": True,
        "prompt_text_equals_source": True,
        "bm25_only_passages": [{"text": c["block"]["text"], "reasons": c["reasons"]} for c in lexical],
    }


async def main():
    sources = sample_sources()
    blocks = [b for source in sources for b in source.blocks]
    # This id has no lexicon patterns and no required regions. Selection can
    # therefore happen only through BM25, using the real retrieval function.
    probe = {"id": "PROOF_NO_PATTERNS", "items": [{"question": "privacy health data information collection sharing consent cookies tracking personal sensitive"}]}
    control = select(probe, Index(blocks))
    assert control and all(r["via"] == "retrieval" for c in control for r in c["reasons"])
    paths = ["backend/blocks.py", "backend/retrieval.py", "backend/lexicon.py",
             "backend/specialists.py", "backend/analysis.py", "backend/app.py",
             "backend/inventory/master-v2.json", "docs/rag/verify_rag.py"]
    print(json.dumps({
        "scope": "Real sample ingestion, retrieval, batching and prompt assembly; external model boundary mocked. No generation-quality claim.",
        "source_sha256": {p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in paths},
        "bm25_without_pattern_or_region_rules": {"selected": len(control), "all_reasons_are_retrieval": True},
        "runs": [await verify_mode(sources, False), await verify_mode(sources, True)],
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
