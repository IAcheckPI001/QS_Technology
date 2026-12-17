"""Offline replay. Run from the repository root using backend/venv."""
import asyncio
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parent
os.environ["APP_ENV_FILE"] = ""
os.environ["DATABASE_URL"] = "postgresql+asyncpg://test:test@localhost:5432/test"
sys.path.insert(0, str(ROOT / "backend"))

import tiktoken
from app.core.config import settings
from app.modules.chatbot.analysis.analyzer import AnalysisError
from app.modules.chatbot.extraction.registry import extend_technical_coverage
from app.modules.chatbot.schemas.default import ChannelType
from app.modules.chatbot.schemas.system import ConversationMessage
from app.modules.chatbot.stages.analysis_stage import AnalysisStage
from evals.analysis_profiles import hybrid_arm, profile_for_turn
from tests.chatbot.agent_fakes import ScriptedToolProvider
from tests.chatbot.test_axis_lookup import make_state


def load(name):
    with (HERE / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(name, rows):
    with (HERE / (name + ".csv")).open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)


questions = {r["id"]: r for r in load("questions")}
extend_technical_coverage(["F54", "F86", "F10T", "10iV", "6AH", "6AVE"])
for flag in ("semantic_key", "paraphrase", "preserve_query", "conditions"):
    setattr(settings, f"crm_review_{flag}_enabled", True)


def make_input(q):
    s = make_state(q["question"], ChannelType.CRM)
    s.request_context = s.request_context.model_copy(update={"verified_tenant": "lab", "public_docs_only": True})
    if q["context"]:
        s.context.conversation.history = [ConversationMessage(role="user", content=q["context"], message_id="earlier")]
    return s


async def replay(q, arm, raw):
    profile = profile_for_turn(arm, has_context=bool(q["context"]))
    s = make_input(q)
    provider = ScriptedToolProvider(analysis_outputs=[json.loads(raw["answer"])] if raw else [])
    stage = AnalysisStage(provider, prompt_version=profile.prompt)
    ctx = stage.build_context_analysis(s.context)
    prompt, schema = stage.analyzer.request_parts(ctx)
    if raw:
        assert (raw["version"], raw["model"], raw["effort"]) == profile
        assert hashlib.sha256(prompt.encode()).hexdigest()[:12] == raw["ph"]
    try:
        await stage.execute(s)
    except AnalysisError:
        if raw is None:
            raise
        return None, prompt, schema
    assert bool(provider.analysis_messages) == bool(raw)
    s.context.query.language = s.analysis.language
    return s, prompt, schema


async def main():
    responses = load("responses")
    by_id = {(r["id"], r["arm"]): r for r in responses}
    assert len(by_id) == len(responses)
    tuning = {r["id"] for r in responses if r["arm"] == "M"}
    assert len(tuning) == 12
    enc = tiktoken.get_encoding("o200k_base")
    rows = []
    for key, q in questions.items():
        for arm in (["A", "B1", "B2", "B3", "M", "L", "D", "C"] if key in tuning else ["A", "B3", "C"]):
            origin = ("M" if q["context"] else "B3") if arm == "D" else arm
            if arm == "C":
                origin = hybrid_arm(make_input(q))
            raw = by_id.get((key, origin))
            if not raw and "partial" in sys.argv:
                continue
            s, prompt, schema = await replay(q, origin, raw)
            subs = s.analysis.sub_queries if s else []
            rewrite = " | ".join(x.standalone_query for x in subs)
            models = ",".join(sorted({m for x in subs for m in x.entities.product_models}))
            intent = subs[0].intent if subs else ""
            targets = "|".join(x.retrieval_scope.targets[0].domain if x.retrieval_scope else x.route.value for x in subs)
            lang = s.analysis.language if s else ""
            missing = [w for w in q["markers"].split(";") if w and w.casefold() not in rewrite.casefold()]
            intent_ok = intent in q["intent"].split("+")
            model_ok = models == q["models"]
            lang_ok = lang == q["lang"]
            correct = intent_ok and model_ok and lang_ok and not missing
            meta = raw or {}
            rows.append(dict(id=key, arm=arm, origin=origin, split="pilot" if key in tuning else "new" if q["new"] == "1" else "old",
                             group=q["group"], fast=int(not raw), ms=int(meta.get("ms", 0)),
                             prompt_tokens=len(enc.encode(prompt)) if raw else 0,
                             schema_tokens=len(enc.encode(json.dumps(schema, ensure_ascii=False, separators=(",", ":")))) if raw else 0,
                             input_tokens=int(meta.get("input", 0)), cached=int(meta.get("cached", 0)),
                             output_tokens=int(meta.get("output", 0)), intent=intent, models=models, language=lang,
                             target=targets, rewrite=rewrite, missing="|".join(missing), intent_ok=int(intent_ok),
                             model_ok=int(model_ok), language_ok=int(lang_ok), valid=int(s is not None), ok=int(correct)))
    save("analysis", rows)
    for split in ("pilot", "new", "all", "model", "complex"):
        old_ids = {x["id"] for x in csv.DictReader((HERE.parent / "2026-12-17-p149-conditions/pairs.csv").read_text(encoding="utf8").splitlines())}
        for arm in (["A", "B1", "B2", "B3", "M", "L", "D"] if split == "pilot" else ["A", "B3", "C"]):
            batch = [x for x in rows if x["arm"] == arm and (x["split"] == split or split == "all"
                     or (split == "model" and not x["fast"]) or (split == "complex" and x["id"] in old_ids))]
            if not batch:
                continue
            ms = sorted(x["ms"] for x in batch)
            print(split, arm, len(ms), *(sum(x[k] for x in batch) for k in ("intent_ok", "model_ok", "language_ok", "ok")),
                  round(mean(ms)), round(median(ms)), ms[(9 * len(ms) - 1) // 10], sum(t > 8000 for t in ms),
                  *(round(mean(x[k] for x in batch)) for k in ("prompt_tokens", "schema_tokens", "input_tokens", "cached", "output_tokens")))
    if "partial" not in sys.argv:
        assert len(rows) == 420 and len(responses) == 216


if __name__ == "__main__":
    asyncio.run(main())
