"""One item-scoped sidecar for explicit matches, optional inference and reader notes."""

from __future__ import annotations

import re

from . import __version__
from .models import Item, fingerprint, item_text
from .provider import PROMPT_VERSION, RUBRIC_VERSION, ProviderError, provider_info, request_analysis

ANALYZER_VERSION = "2"
MAX_FINDINGS = 3
_MAX_TEXT = 200 + 2 + 12_000
_CATEGORIES = ("support", "choice", "treatment")
_STATUSES = ("not_analyzed", "completed", "insufficient_context", "failed", "partial")


def _fields(value, keys: str):
    if not isinstance(value, dict) or value.keys() != set(keys.split()):
        raise ValueError(f"Expected an object with exactly these fields: {keys}")


def _string(value, limit: int, optional: bool = False):
    if not isinstance(value, str) or len(value) > limit or (not optional and not value.strip()):
        raise ValueError(f"Expected a string of up to {limit} characters")
    value.encode("utf-8")  # Reject lone surrogates, even in imported notes.


def _list(value, low: int, high: int):
    if not isinstance(value, list) or not low <= len(value) <= high:
        raise ValueError(f"Expected a list with {low} to {high} entries")
    return value


def _limitations(values, maximum=3):
    for value in _list(values, 1, maximum):
        _string(value, 300)


def _validate_finding(text: str, finding: dict):
    _fields(finding, "id category spans explanation status limitations review note")
    _string(finding["id"], 100)
    _string(finding["explanation"], 500)
    _string(finding["note"], 500, optional=True)
    _limitations(finding["limitations"])
    if finding["category"] not in _CATEGORIES or finding["status"] not in ("supported", "tentative"):
        raise ValueError("Invalid finding category or status")
    if finding["review"] not in ("unreviewed", "accepted", "disputed"):
        raise ValueError("Invalid reader review")
    for span in _list(finding["spans"], 1, 3):
        _fields(span, "start end quote")
        start, end, quote = span["start"], span["end"], span["quote"]
        _string(quote, 500)
        if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text):
            raise ValueError("Invalid evidence bounds")
        if text[start:end] != quote:
            raise ValueError("Quoted evidence does not match the supplied text")


def validate_assessment(item: Item, data: dict) -> dict:
    """Validate against current text. Never rebase stale offsets or discard a reader's notes."""
    _fields(
        data,
        "schema_version version item_id text_fingerprint status scope language limitations "
        "verification provenance findings",
    )
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("Unsupported assessment schema")
    if data["item_id"] != item.id or data["text_fingerprint"] != fingerprint(item):
        raise ValueError("Wrong item or stale text fingerprint")
    _string(data["version"], 100)
    _string(data["language"], 32)
    _string(data["scope"], 500)
    status = data["status"]
    _limitations(data["limitations"], 4 if status == "partial" else 3)
    if status not in _STATUSES or data["verification"] != "not_assessed":
        raise ValueError("Invalid assessment or verification status")
    provenance = data["provenance"]
    _fields(provenance, "analyzer analyzer_version rubric_version model prompt_version")
    if (
        provenance["analyzer"] not in ("offline", "contextual", "authored")
        or provenance["rubric_version"] != RUBRIC_VERSION
    ):
        raise ValueError("Unsupported analyzer or rubric")
    _string(provenance["analyzer_version"], 100)
    contextual = provenance["analyzer"] == "contextual"
    _string(provenance["model"], 150, optional=not contextual or status in ("failed", "not_analyzed"))
    _string(provenance["prompt_version"], 100, optional=not contextual)
    if not contextual and (provenance["model"] or provenance["prompt_version"]):
        raise ValueError("Model and prompt information require a contextual analyzer")
    findings = _list(data["findings"], 0, MAX_FINDINGS)
    if (status == "partial" and not findings) or (status not in ("completed", "partial") and findings):
        raise ValueError("Findings do not match the assessment status")
    text = item_text(item)
    for finding in findings:
        _validate_finding(text, finding)
    if len({finding["id"] for finding in findings}) != len(findings):
        raise ValueError("Finding IDs must be distinct within the assessment")
    return data


# Whole direct assertions only. Context cues below make this intentionally conservative.
_RULES = (
    (
        "support",
        r"(?:this is|(?:that|it)(?: is|['’]s)) true because I(?: am|['’]m) (?:honest|sincere)",
        "The sentence offers the speaker’s sincerity as proof of a claim. Sincerity alone cannot establish truth.",
    ),
    (
        "choice",
        r"(?:disagreement|dissent) (?:proves|means|does not prove) (?:disloyalty|betrayal)",
        "The sentence treats disagreement as evidence of disloyalty without addressing the objection.",
    ),
    (
        "choice",
        r"only (?:corrupt|disloyal) people (?:question|challenge) (?:this|the|our) \w+(?: \w+){0,4}",
        "The wording casts questions about a proposal as a sign of bad character.",
    ),
    (
        "treatment",
        r"(?:these|those) people are (?:vermin|parasites)",
        "The sentence describes people as pests rather than criticizing particular conduct.",
    ),
)
# A report can introduce a quotation several sentences earlier or credit it later.
# Keep these vetoes across the entire text, including the title.
_VOICE = re.compile(
    r"\b(?:false|satire|sarcasm|said|says?|wrote|writes?|reported|quoted?|according to|"
    r"condemn\w*|reject\w*|disavow\w*|object to|their words|the following|"
    r"(?:that|this|those|these) (?:line|words|phrase|statement|accusation)|"
    r"(?:those|these) (?:are|were) [^.!?\n]{0,70}\bwords|"
    r"(?:that|this|it) (?:is|was) (?:wrong|untrue)|disagree with (?:that|this))\b|"
    r"(?:\bnot|\bnever|n['’]t) (?:true|so|my words|what I|say|agree|believe|think|endorse|"
    r"accept (?:that|this|such))\b",
    re.I,
)
_NEGATION = re.compile(r"\b(?:not|never)\b|n['’]t\b", re.I)
_QUOTE = re.compile(r"""["“”‘]|(?<!\w)['’]|['’](?!\w)""")
# Only a short, closed, single-line double quotation can be set aside elsewhere.
_CLOSED = re.compile(r'"[^"“”\n]{1,200}"|“[^"“”\n]{1,200}”')
_BREAK = re.compile(r"\n[ \t\r]*\n")
_OFFLINE_LIMIT = (
    "English explicit patterns only. A miss cannot rule out indirect pressure or other reasoning gaps."
)


def _finding(number, category, spans, explanation, status, limitations):
    return {
        "id": f"f{number}",
        "category": category,
        "spans": spans,
        "explanation": explanation,
        "status": status,
        "limitations": limitations,
        "review": "unreviewed",
        "note": "",
    }


def _offline(text: str, title_length: int) -> dict:
    observations = []
    title = text[:title_length]
    ambiguous = _VOICE.search(text) or _QUOTE.search(_CLOSED.sub("", text))
    guarded = _NEGATION.search(text) or _QUOTE.search(text)
    for category, pattern, explanation in _RULES:
        for match in re.finditer(rf"\b{pattern}\b", text, re.I):
            start, end = match.span()
            before, after = text[:start].rstrip(), text[end:]
            # Keep original offsets. Only relax a veto across a blank line, never
            # across punctuation alone. A headline can frame the entire body.
            paragraph = _BREAK.split(text[:start])[-1] + _BREAK.split(text[start:], maxsplit=1)[0]
            local = title + "\n" + paragraph
            if (
                ambiguous
                or _NEGATION.search(local)
                or _QUOTE.search(local)
                or end - start > 500
                or (start not in (0, title_length + 2) and not before.endswith((".", "!", "?")))
                or (end != title_length and not re.match(r"(?:[.!](?:\s|$)|$)", after))
            ):
                return {
                    "status": "insufficient_context",
                    "limitations": [
                        "A possible match exceeds the quote limit or has unclear attribution, negation or boundaries.",
                        _OFFLINE_LIMIT,
                    ],
                }
            span = {"start": start, "end": end, "quote": match.group()}
            in_title = start < title_length
            observations.append(
                _finding(
                    len(observations) + 1,
                    category,
                    [span],
                    explanation,
                    "tentative" if in_title or guarded else "supported",
                    [
                        "This concerns the headline alone. The body may describe or criticize this framing."
                        if in_title
                        else "A separate paragraph contains negation or a quote. Check whether it changes who is speaking or what they mean."
                        if guarded
                        else "A literal reading only. Implicit quotation or satire may change the meaning."
                    ],
                )
            )
            break
    if not observations and len(text[title_length + 2 :].split()) <= 5:
        return {
            "status": "insufficient_context",
            "limitations": [
                "Too little body text for this scan without a complete explicit match.",
                _OFFLINE_LIMIT,
            ],
        }
    return {
        "status": "completed",
        "findings": observations[:MAX_FINDINGS],
        "limitations": [_OFFLINE_LIMIT, "At most one example per pattern and three observations overall."],
    }


def _resolve(text: str, quote: str) -> dict:
    _string(quote, 500)
    start = text.find(quote)
    if start < 0 or text.find(quote, start + 1) >= 0:
        raise ValueError("Missing or ambiguous quote")
    return {"start": start, "end": start + len(quote), "quote": quote}


def _contextual(text: str, result: dict) -> dict:
    _fields(result, "status limitations findings")
    _limitations(result["limitations"])
    raw = _list(result["findings"], 0, MAX_FINDINGS)
    if result["status"] not in ("completed", "insufficient_context") or (
        result["status"] == "insufficient_context" and raw
    ):
        raise ValueError("Invalid provider status")
    findings = []
    for number, candidate in enumerate(raw, 1):
        try:
            _fields(candidate, "category quotes explanation status limitations")
            finding = _finding(
                number,
                candidate["category"],
                [_resolve(text, q) for q in _list(candidate["quotes"], 1, 3)],
                candidate["explanation"],
                candidate["status"],
                candidate["limitations"],
            )
            _validate_finding(text, finding)
            findings.append(finding)
        except ValueError:
            continue
    if raw and not findings:
        raise ValueError("No valid findings")
    if len(findings) != len(raw):
        return {
            "status": "partial",
            "findings": findings,
            "limitations": [
                f"{len(raw) - len(findings)} of {len(raw)} model observations failed validation and were omitted.",
                *result["limitations"],
            ],
        }
    return {**result, "findings": findings}


def inspect_item(
    item: Item, *, language: str = "en", contextual: bool = False, consent: str | None = None
) -> dict:
    """Analyze only on request. No dataset, profile, scores or history enter either analyzer."""
    if type(contextual) is not bool:
        raise ValueError("contextual must be a boolean")
    _string(language, 32)
    text = item_text(item)
    model = provider_info()["model"] if contextual else ""
    assessment = {
        "schema_version": 1,
        "version": __version__,
        "item_id": item.id,
        "text_fingerprint": fingerprint(item),
        "verification": "not_assessed",
        "language": language,
        "findings": [],
        "provenance": {
            "rubric_version": RUBRIC_VERSION,
            "analyzer": "contextual" if contextual else "offline",
            "analyzer_version": ANALYZER_VERSION,
            "model": model,
            "prompt_version": PROMPT_VERSION if contextual else "",
        },
    }
    if language != "en" or len(text) > _MAX_TEXT:
        result = {
            "status": "not_analyzed",
            "limitations": [
                "Unsupported language. Only declared English is supported."
                if language != "en"
                else "Text exceeds 12,202 code points. No partial text was sent."
            ],
        }
    elif contextual:
        try:
            raw = request_analysis(text, consent, model)
            try:
                result = _contextual(text, raw)
            except ValueError:
                result = {"status": "failed", "limitations": ["Invalid provider observations or evidence."]}
        except ProviderError as exc:
            result = {"status": "failed", "limitations": [str(exc)]}
    else:
        result = _offline(text, len(item.title))
    if result["status"] in ("not_analyzed", "failed"):
        scope = "No completed analysis."
    else:
        method = (
            "English model interpretation, which may be wrong."
            if contextual
            else "English literal patterns for sincerity as proof, loyalty or character tests and pest comparisons."
        )
        scope = (
            f"Full title and body ({len(text):,} of {_MAX_TEXT:,} code points). {method} No external context."
        )
    return validate_assessment(item, {**assessment, **result, "scope": scope})
