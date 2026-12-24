"""Tone of news about each competitor. A tone counts only if the words quoted for it are really in the article."""
from __future__ import annotations

import re
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from sentinelle_contracts import AnalysisResult, AnalysisType, Evidence, Finding, ProcessedRecord, RecordType
from sentinelle_llm import Gateway, LLMRequest, load_prompt, untrusted

MAX_ARTICLES, BATCH = 40, 10


class Tone(BaseModel):
    id: int
    tone: Literal["positive", "negative", "neutral"]
    quote: str


class Tones(BaseModel):
    texts: list[Tone]


def _flat(s: str) -> str:
    return re.sub(r"\W+", " ", s.lower()).strip()


def read_tone(llm: Gateway, records: list[ProcessedRecord], competitors: list[str], *, execution_id: UUID, config_version: int) -> AnalysisResult:
    news, table, findings, unproven = [p for p in records if p.record_type == RecordType.NEWS_ARTICLE], [], [], 0
    prompt, skipped, read = load_prompt("sentiment"), 0, 0
    for name in competitors:
        about = [p for p in news if re.search(rf"(?<!\w){re.escape(name.lower())}(?!\w)", p.clean_text.lower())]
        skipped += max(0, len(about) - MAX_ARTICLES)
        about = about[:MAX_ARTICLES]
        tones: dict[int, tuple[str, str]] = {}
        for start in range(0, len(about), BATCH):
            part = about[start:start + BATCH]
            text = f"Company: {name}\n" + untrusted("\n".join(f"[{i}] {p.clean_text[:1500]}" for i, p in enumerate(part)))
            for t in llm.structured("classify", LLMRequest(prompt.render(), text, prompt_version=prompt.id), Tones).texts:
                if not 0 <= t.id < len(part):
                    continue
                proven = t.tone == "neutral" or (bool(_flat(t.quote)) and _flat(t.quote) in _flat(part[t.id].clean_text))
                unproven += not proven
                tones[start + t.id] = (t.tone if proven else "neutral", t.quote)
        if not tones:
            continue
        read += len(tones)
        count = {k: sum(1 for x, _ in tones.values() if x == k) for k in ("positive", "neutral", "negative")}
        score = (count["positive"] - count["negative"]) / len(tones)
        tone = "positive" if score > 0.2 else "negative" if score < -0.2 else "neutral"
        table.append({"competitor": name, "articles": len(tones), **count, "score": round(score, 2), "tone": tone})
        if tone != "neutral":
            shown = [(about[i], q) for i, (x, q) in sorted(tones.items()) if x == tone][:4]
            findings.append(Finding(title=f"News about {name} is mostly {tone} ({count[tone]} of {len(tones)})", detail=" / ".join(f"“{q}”" for _, q in shown),
                                    confidence="medium" if len(tones) >= 10 else "low",
                                    evidence=[Evidence(processed_id=p.processed_id, raw_record_id=p.raw_record_id, source_url=p.source_url) for p, _ in shown]))
    notes = ["Tone is read by an AI model from titles and summaries. Irony and mixed opinions are easily misread."]
    if unproven:
        notes.append(f"{unproven} tone(s) counted as neutral: the words quoted for them are not in the article.")
    if skipped:
        notes.append(f"{skipped} article(s) not read: the limit is {MAX_ARTICLES} per competitor.")
    return AnalysisResult(analysis_type=AnalysisType.SENTIMENT, execution_id=execution_id, config_version=config_version,
                          summary=f"Tone of {read} mention(s) for {len(table)} competitor(s).",
                          table=table, findings=findings, limitations=notes)
