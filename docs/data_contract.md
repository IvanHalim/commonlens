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

Blank or null score values are unknown, not zero observations. Validation rejects NaN, Infinity, booleans used as scores, and out-of-range values. Unknown extra item fields are not retained by the normalized export.

## CSV

Required header:

```csv
id,title,body,source,topic,viewpoint,published_at
```

Add optional columns using the same names as JSON. Use standard CSV quoting for commas and newlines. `ratings`, when present, contains a JSON object encoded as a CSV field. JSON is usually easier for audience ratings and custom profiles.

CSV does not carry a full provenance envelope. It receives `kind: imported` and a placeholder licensing reminder. Use a JSON bundle for research exports that need a documented license and methodology.

## Annotation guidance

Keep these dimensions separate:

- **Perspective:** the argument or policy position on the topic. Multiple valid taxonomies are possible.
- **Evidence:** whether reasons, methods and limitations are inspectable; assess factual accuracy separately where needed.
- **Hostility:** contempt, dehumanization or personal/group attacks. A critical argument or justified anger is not automatically hostile.
- **Approval:** usefulness judgments from documented panels. Approval is not a truth label.

The current ranker does not enforce a minimum-quality gate. Evidence is a soft bonus, so unfamiliar content can still receive an exploration bonus. For a real application, test independently justified quality constraints on a common candidate pool before applying diversity objectives.

## Data limits and storage

The CLI accepts files up to 2,000,000 bytes. The browser accepts files up to 1,500,000 bytes, leaving room for the JSON request envelope; API request bodies are limited to 2,000,000 bytes. A normalized custom dataset is sent to the local server for each experiment. It is not persisted there. Local usefulness ratings are stored in the browser under `commonlens.feedback.v1` and can be cleared from the Experiments page.

