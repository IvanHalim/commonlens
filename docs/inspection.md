# Inspecting one item

Open **Inspect reasoning** on a post, then choose **Check explicit patterns** for a local English scan, import a JSON assessment or opt in to **Request model interpretation** from a configured provider. Inspection never changes eligibility, scores, order or label inputs. Reader reviews and notes have no training effect.

## Reading rubric v1

| Question | What to look for |
|---|---|
| What supports the claim? (`support`) | Trace a stated reason, source or assumption to its conclusion. Identify circular support, gaps or a shift between facts and values. Distinguish testimony, preferences, empirical claims and moral premises. |
| Can the reader question and choose? (`choice`) | Look at what a loyalty test, restriction, dismissal of emotion or appeal to a worthy goal asks someone to accept. Check the actual scope and rationale. |
| How are people treated? (`treatment`) | Identify wording that threatens, dehumanizes, humiliates, blames a group or shames someone into dropping a complaint. Separate it from criticism of conduct, beliefs, policies and institutions, or a report condemning abuse. |

Read the whole passage, including other paragraphs. Preserve attribution, quotation, negation, uncertainty and satire. Anger can accompany evidence. Polite wording can exert pressure. Neither tone, sincerity, courage, popularity, claimed neutrality nor expertise alone establishes truth. Identify what a phrase justifies or dismisses before interpreting it. Ordinary framing, persuasion and strong disagreement can be legitimate.

Respect personal boundaries, voluntary choices, encouragement, doctrine, advocacy, privacy and safety. A protective rationale still needs scrutiny of the restriction it supports. Compare standards only with both cases and criteria in the passage. Equal criticism cannot demonstrate fairness, and unequal conclusions alone cannot establish bias. Attribute membership criteria without deciding authenticity or assuming they shifted.

A missing source limits what this passage establishes. Evidence may exist elsewhere and a short passage need not cover every alternative. Discuss one inference at a time. Avoid verdicts about people, hidden intent, effects or the whole item. **Supported** means the words support this reading. **Tentative** signals interpretive uncertainty. External facts remain unassessed in both cases.

## Offline scope

The deterministic English [scanner](../commonlens/inspection.py) still uses four case-insensitive patterns. Examples include “This is true because I am honest”, “Disagreement proves disloyalty”, “Only corrupt people question this plan” and “Those people are vermin”. Analyzer v2 also recognizes contractions such as “That’s true because I’m honest!” A question can precede a direct assertion. A question mark ending the candidate or a bare line break before a continuation leaves its meaning uncertain.

For each possible match the scanner checks the title, the matching paragraph and cues elsewhere in the full text.

- Recognized attribution or repudiation can block a match anywhere, even after several sentences or in a later paragraph. In `note-22` the letter writer credits the opening accusation to a contractor and objects to it. The scanner abstains on the whole item.
- Quotation or negation cues in the title or matching paragraph also trigger abstention. Even an unrelated “I don't mind the rain” in the same paragraph blocks the match in `note-26`.
- Across a blank line, an ordinary negation or a closed, single-line double quotation of up to 200 characters can leave a match **tentative**. In `note-13` the treasurer's absence and a loyalty test occur in separate paragraphs. Check whether the paragraphs really are independent. Unresolved quotation marks still block the match. A headline finding is always tentative because the body may challenge it.

Unclear boundaries or a match too long to quote can also prompt abstention. Without a complete match, five or fewer whitespace-separated body words count as insufficient context. The scan returns at most one example per pattern and three findings overall. Implicit attribution, humor, informal wording and indirect pressure across paragraphs can defeat the rules. A completed scan with zero findings offers no general assurance. Both analyzers use the declared language (default `en`) without language detection. Other declared languages skip analysis. Code-switching has no established support.

The [coverage table](coverage.md#inspection-coverage) compares both scanners on the [noticeboard cases](../examples/inspection_cases.json) and records a miss on the original choir renewal notice. Compare that scan with the [authored reading](../examples/roll.assessment.json), which connects evidence across two paragraphs.

```bash
python -m commonlens inspect roll --data examples/reasoning.json
python -m commonlens inspect roll --data examples/reasoning.json --import-assessment examples/roll.assessment.json
```

## JSON sidecar v1

Use the CLI to generate a complete example and record a different reading.

```bash
python -m commonlens inspect energy-01 --output outputs/energy.json
python -m commonlens inspect energy-01 --import-assessment outputs/energy.json \
  --finding f1 --review disputed --note "The body is reporting the slogan." \
  --output outputs/energy-reviewed.json
```

Import the reviewed file on the same post. The browser and CLI accept one UTF-8 JSON object per file up to 500,000 bytes. The fields below are required and extra keys are rejected.

The CLI writes JSON to standard output unless `--output` names a file. Choose a new file for each scan. To edit a finding's note or review in place, explicitly name the same file for `--import-assessment` and `--output`. A successful scan or abstention exits with code 0. Failed, partial or skipped analyses return the assessment with exit code 1. Invalid requests and rejected imports exit with code 2. A configured provider preview prints its disclosure to standard error without producing a result file.

| Object | Fields and constraints |
|---|---|
| Assessment | Integer `schema_version` 1, software `version` string, `item_id`, `text_fingerprint`, `language`, `scope`, `status`, `verification` fixed to `not_assessed`, `limitations`, `provenance`, `findings` |
| Provenance | `analyzer` is `offline`, `contextual` or `authored`. CommonLens v0.3 and v0.4 record `analyzer_version` `"2"` and `rubric_version` `"1"`. Imports retain their original versions. Contextual output includes a public `model` ID and `prompt_version` `"1"`. Both fields are empty strings for other paths. Identify authored sources in the scope and version. |
| Finding | Assessment-local unique string `id`, `category` from the rubric, `status` of `supported` or `tentative`, `explanation`, `limitations`, one to three `spans`, `review` of `unreviewed`, `accepted` or `disputed`, and `note` (empty string allowed). Each inherits the assessment’s item, fingerprint and provenance. |
| Span | Integer `start` inclusive and `end` exclusive plus the exact `quote`. Multiple spans can connect separate paragraphs. |

The inspected text is the loaded `title + "\n\n" + body`, up to 12,202 Unicode code points including both line feeds. Use the strings after [dataset validation](data_contract.md) trims outer whitespace. The fingerprint is lowercase SHA-256 hex over this exact UTF-8 text. Python uses `text[start:end]`. In a browser use `Array.from(text).slice(start, end).join("")` so an emoji such as 🔧 takes one index. No extra normalization is applied. Import rejects a mismatched ID or fingerprint, invalid bounds or a quote that differs even by a newline.

An assessment contains at most three findings. Each limitations list has one to three strings up to 300 characters each, with room for an extra failure message at assessment level on partial results. Quotes, explanations, notes and scope have a 500-character limit each. IDs and versions have a 100-character limit. Model IDs allow 150 and language declarations allow 32.

| Status | Meaning |
|---|---|
| `not_analyzed` | Skipped, for example because the declared language is unsupported. The drawer also starts here. |
| `completed` | Finished within the stated scope, possibly with no observation |
| `insufficient_context` | Abstention because the available wording or context was insufficient |
| `failed` | Configuration, provider or output failure |
| `partial` | Some model findings failed validation. The valid ones remain visible alongside the failure count. |

Only completed and partial assessments can contain findings. Structural validation cannot authenticate an imported attribution or verify an interpretation. Changing the review or note preserves the original evidence and explanation. The browser asks before rescanning or replacing an assessment with a valid import. Cancel to keep the current result. Adding a passage keeps existing assessments. Save a [session](data_contract.md#reading-session-v1) before reloading or changing collections to preserve the current assessment for each item, including hidden items. An individual assessment export contains only the selected post’s inspection. Quotes and notes in both files may be private. Reopening a session never restores consent.

## Optional contextual adapter

Configure the local server or CLI process with the following environment variables.

- `COMMONLENS_ENDPOINT` is the full HTTPS Chat Completions URL ending in `/v1/chat/completions` or `/chat/completions` immediately after the host and optional port. Plain HTTP is limited to `localhost`, `127.0.0.1` or `[::1]`. User information, queries and fragments are rejected.
- `COMMONLENS_MODEL` is a public model ID. Prefer a versioned ID since an alias can change.
- `COMMONLENS_API_KEY` is the private bearer credential, supplied through the environment. Keep it out of URLs, commands, files and model names.

Check the destination and fields in the drawer, then enable one request. From the CLI, preview first. Run the second command only if the destination and transmission are acceptable.

```bash
python -m commonlens inspect energy-01 --contextual
python -m commonlens inspect energy-01 --contextual --send-to "$COMMONLENS_ENDPOINT"
```

The adapter sends the rubric and JSON instructions as a system message, the combined text as a JSON string field in a separate user message, the model ID and generation settings. Authentication uses an HTTP header. Profiles, ratings, reader notes, other items and URL metadata stay local. Links inside the title or body remain text. Use a trusted endpoint without provider-side tools and check its retention policy. CommonLens offers no tools or file access to the model, follows no redirects and never executes emitted instructions. Untrusted wording may still influence model answers.

The endpoint must accept `response_format={"type":"json_object"}` and `max_tokens=1600`. The [versioned prompt and transport](../commonlens/provider.py) expect a completed Chat Completions choice containing JSON. The model supplies unique literal quotes. CommonLens locates their offsets, rejects missing or ambiguous matches and assigns IDs and review state locally. Refused, truncated and malformed responses are failures. There is one request per item, one in flight per process, no retries or cache, a 128 KiB request ceiling, a 64 KiB response ceiling and a 20-second socket timeout with an elapsed deadline for transmission and reading. System name resolution can take longer. Results may vary between requests.

The [optional batch evaluation](evaluation.md) uses this same adapter with a separate preview, an explicit destination and a request cap. Each request contains only the current item's text and the shared instructions and settings. Reference expectations and external judgments stay local. Integration tests use mocks. Live model quality remains unevaluated.
