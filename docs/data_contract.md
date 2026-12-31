# Data contract · schema version 1

All ranking inputs are explicit. No live data collection, sentiment service or hidden political profiling is included.

## JSON bundle

```json
{
  "schema_version": 1,
  "dataset": {
    "id": "example-v1",
    "title": "A documented experiment",
    "kind": "curated",
    "description": "Describe collection and annotation methods here.",
    "license": "State the actual redistribution terms.",
    "rating_groups": ["panel_a", "panel_b"]
  },
  "items": [{
    "id": "post-001",
    "title": "An example proposal",
    "body": "A short original example for the import schema.",
    "source": "Example source",
    "source_family": "Shared local desk",
    "topic": "urban_mobility",
    "viewpoint": "transit_first",
    "published_at": "2026-11-01T00:00:00Z",
    "quality": 0.8,
    "hostility": 0.1,
    "engagement": 0.5,
    "ratings": {
      "panel_a": {"mean": 0.75, "count": 12},
      "panel_b": {"mean": 0.65, "count": 10}
    },
    "annotation_note": "Illustrative values, not measured judgments.",
    "url": ""
  }],
  "profiles": [{
    "id": "reader",
    "label": "Interested reader",
    "interests": {"urban_mobility": 1.0},
    "query": "access travel reliable service"
  }]
}
```

The example is a format illustration. Its annotations are invented.

## Fields and constraints

| Field | Meaning and rule |
|---|---|
| `schema_version` | Integer `1` |
| `dataset.kind` | `synthetic`, `curated`, or `imported` |
| `dataset.id`, `title`, `description`, `license` | Required nonempty strings, each at most 2,000 characters |
| `items` | 1–1,000 items; IDs must be unique |
| `id`, `source`, `topic` | Nonempty strings up to 100 characters |
| `source_family` | Optional string up to 100 characters. Blank or omitted means unknown. Used only for descriptive counts. |
| `title` | Nonempty string up to 200 characters |
| `body` | String up to 12,000 characters; defaults to empty in JSON |
| `viewpoint` | Topic-specific label up to 100 characters; defaults to `unspecified` |
| `published_at` | ISO 8601 timestamp with explicit timezone; normalized for chronological sorting |
| `quality` | Optional finite 0–1 evidence/reasoning annotation; not a verified truth score |
| `hostility` | Optional finite 0–1 hostility annotation; not disagreement or anger intensity |
| `engagement` | Optional finite 0–1 supplied proxy; missing values rank as zero in the engagement baseline |
| `ratings` | Optional audience-panel objects with finite 0–1 mean and positive integer count |
| `annotation_note` | Provenance/rubric note, up to 2,000 characters |
| `url` | Empty or an HTTP(S) source URL, up to 2,000 characters; no URL is fetched by the backend |
| `profiles` | Optional 1–30 explicit-interest profiles; IDs must be unique |
| `interests` | Known topic names mapped to finite 0–1 interests, with at least one positive value |
| `query` | Optional query string, up to 1,000 characters |

Omitting profiles produces a `reader` profile with interest 1.0 in every imported topic. Omitting `rating_groups` derives the expected panel names from the supplied ratings. If you want absent panels to reduce coverage, explicitly include their names in `rating_groups`. There are at most 30 panels. Panels with fewer than the configured minimum count do not support an approval bonus.

Use null or omit a score in JSON, or leave a CSV score blank, to record an unknown value. A supplied zero is an observation. Validation rejects NaN, Infinity, booleans used as scores, and out-of-range values. Text fields must be valid Unicode. The loader strips outer whitespace and drops unrecognized item fields. Empty family labels are omitted from normalized JSON so older datasets retain their fingerprints.

## CSV

Required header:

```csv
id,title,body,source,topic,viewpoint,published_at
```

Add optional columns using the same names as JSON. Use standard CSV quoting for commas and newlines. CSV imports normalize CRLF and CR to LF, including inside quoted fields, so the CLI and browser agree on evidence offsets. `ratings`, when present, contains a JSON object encoded as a CSV field. JSON is usually easier for audience ratings and custom profiles.

CSV does not carry a full provenance envelope. It receives `kind: imported` and a placeholder licensing reminder. Use a JSON bundle for research exports that need a documented license and methodology.

## Reproducing a selection

Keep the normalized dataset JSON with the exported result. Loading a CSV from a path uses the filename stem as its title, while browser imports use “Imported CSV”. Both metadata and item order are part of the fingerprint. In Python, `dataset.fingerprint()` returns the lowercase SHA-256 hex digest of `json.dumps(dataset.to_dict(), sort_keys=True, ensure_ascii=False).encode("utf-8")`.

Comparison, sweep, simulation and scenario exports include the CommonLens version and `python_version`. Use the same Python runtime to reproduce full-precision numbers. Floating-point sums can differ in the last digits across versions, which can matter for near-ties.

| Output | How to read it |
|---|---|
| Comparison JSON | `version`, dataset metadata and fingerprint, `request` with profile, query override and effective query, filters, options and policies, plus `warnings`, `baseline` and `runs`. Browser exports also name the displayed pair. |
| Run | `metrics` includes `eligible` and `selected` counts, distributions, duplicate ID groups, missing labels and a separate `shortfall`. Ranked `items` include the original supplied annotations, text fingerprints, scores, contributions and explanations. |
| Changes | Each policy reports changed item IDs and one-based `before` and `after` positions relative to the default CommonLens baseline. Null denotes absence from that selection. |
| Sweep CSV | One row per exploration setting. `recipe` is a JSON cell containing policy, profile ID, query override, topic filters, requested size and options. Version and dataset fingerprint are separate columns. |
| Simulation JSON | Version, dataset fingerprint, profile, seed, rounds, reinforcement, assumptions including ranking options, and traces. No seed is used for deterministic comparison or sweeps. |

### Reading annotations

Keep inspection results in separate [versioned JSON sidecars](inspection.md#json-sidecar-v1), one per post. A sidecar cannot supply ranking inputs. For an example with two evidence spans, import [this authored assessment](../examples/roll.assessment.json) on `roll` from [the inspection examples](../examples/reasoning.json). The CLI and browser validate the current post's ID and exact title/body fingerprint. Use the sidecar for analyzer versions, text evidence, uncertainty and reader notes.

The loopback API accepts `POST /api/inspect` with JSON containing `item_id`, optionally a custom `dataset` and the ranked item's `text_fingerprint`. To validate an import include `assessment`. For a scan, omit that field and supply the declared `language` (English by default). Only a contextual request uses `contextual: true` and requires a current fingerprint and `consent` matching the destination shown in `GET /api/bootstrap`. The response wraps the sidecar in `assessment`. Check its status even on HTTP 200.

### Evaluation files

[Noticeboard passages](../examples/inspection_cases.json) use the same dataset contract. [Manifest v1](../examples/inspection_manifest.json) is a separate UTF-8 JSON object with integer `schema_version` 1, `origin` of `machine_authored_synthetic`, `review_status` of `unreviewed` and one row per item in `cases`. Each row contains `id`, `family`, `language`, `split`, `category`, `expectation`, `rationale` and `evidence`. Each family belongs to one split, either `development` or `reserved`. The expectation, category and quotation rules also apply to [external judgments](evaluation.md#importing-judgments). The script stores those separately. Neither the manifest nor the review file is a source of ranking annotations or model context.

The [v0.2 snapshot](../examples/inspection_v02.json) records `commit`, `python_version`, `dataset_fingerprint`, `manifest_fingerprint` and validated v1 `assessments` keyed by item ID. The manifest digest uses SHA-256 over UTF-8 bytes of Python's `json.dumps(manifest, sort_keys=True, ensure_ascii=False)`. It always covers the full file, even if the [scenario report](evaluation.md#reading-the-report) includes only the selected rows. Keep both inputs alongside the report. A text fingerprint uses only the exact title, two newlines and the body.

## Annotation guidance

Keep these dimensions separate:

- **Perspective:** the argument or policy position on the topic. Multiple valid taxonomies are possible.
- **Evidence:** whether reasons, methods and limitations are inspectable; assess factual accuracy separately where needed.
- **Hostility:** contempt, dehumanization or personal/group attacks. A critical argument or justified anger is not automatically hostile.
- **Approval:** usefulness judgments from documented panels. Approval is not a truth label.

The current ranker does not enforce a minimum-quality gate. Evidence is a soft bonus, so unfamiliar content can still receive an exploration bonus. For a real application, test independently justified quality constraints on a common candidate pool before applying diversity objectives.

## Data limits and storage

The CLI accepts files up to 2,000,000 bytes. The browser accepts files up to 1,500,000 bytes, leaving room for the JSON request envelope; API request bodies are limited to 2,000,000 bytes. A normalized custom dataset is sent to the local server for each experiment. It is not persisted there. Local usefulness ratings are stored in the browser under `commonlens.feedback.v1` and can be cleared from the Experiments page.

These dataset limits apply to the full encoded request, so a normalized file near the limit can still exceed it. Inspection files have a separate 500,000-byte limit. The browser retains the latest assessment per item in memory until it is replaced, cleared, the dataset changes or the page reloads. There is no automatic inference cache. Usefulness entries contain a dataset fingerprint, item ID, boolean rating and timestamp. The latest rating replaces the previous one for that item and dataset. It only changes the saved feedback list, button state and count. Storage errors are visible and exports remain available.

