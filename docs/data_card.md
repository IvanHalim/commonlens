# Data card: the CommonLens sandbox

**Dataset ID:** `commonlens-fictional-v1`  
**Version:** 1  
**Type:** synthetic, original fictional text  
**Size:** 60 posts, five topics, three perspectives per topic, four interest presets

## Purpose and provenance

The corpus was authored for this project. It contains hypothetical proposals and explicitly fictional commentary. It was not collected from social media, copied from news articles or produced by a survey. Source names and audience panels are fictional. The timestamps organize examples and do not identify actual publication events.

Topics are AI and work, urban mobility, housing, energy and digital privacy. Each topic has 12 posts, with four examples in each of three topic-specific positions. Every perspective includes constructive and hostile examples. A conditional or mixed position is not automatically constructive.

## Annotation generation

`scripts/build_demo.py` contains all original text and the deterministic annotation construction. The evidence, hostility and engagement arrays are hand-authored design fixtures. The engagement scores intentionally favor several hostile examples, while some constructive examples also receive high scores. This construction makes the behavior easy to observe and biases any assessment of effectiveness.

The three audience panels have invented means and counts. Broad approval is authored for several different positions; it is not exclusive to the middle position. Counts do not represent people. Annotations must not be described as empirical labels or independent human judgments.

The data intentionally includes a concentrated source for attention-grabbing posts. That is a test scenario, not a claim that source diversity always improves quality.

## Intended uses

- Exercising the implementation and data validation.
- Explaining ranking objectives and score contributions.
- Learning to interpret descriptive metrics and parameter trade-offs.
- Testing that changed settings lead to reproducible changed feeds.

## Unsupported uses

- Estimating the prevalence of hostility, misinformation or viewpoints on a real platform.
- Claiming a ranking method reduces real-world polarization or improves well-being.
- Training or evaluating a real-world truth, ideology or toxicity classifier.
- Reporting the supplied panel scores as collected human ratings.

## Additional fixtures

The [reading room](../examples/reading_room.json) and [reasoning](../examples/reasoning.json) corpora and [authored assessment](../examples/roll.assessment.json) are original synthetic development fixtures separate from the unchanged 60-post demo. The [coverage table](coverage.md) documents their intended contrasts and limitations.

The [noticeboard](../examples/inspection_cases.json) adds 54 original, machine-authored fictional passages. The [manifest](../examples/inspection_manifest.json) contains machine-authored expectations, rationales, quotes and family assignments. All references are unreviewed. The 37 development items include a request for external verification and one Indonesian passage as separate scope checks. The remaining 17 items belong to six families reserved until the scanner was frozen. The [v0.2 snapshot](../examples/inspection_v02.json) records prior analyzer output on these same texts. See the [evaluation guide](evaluation.md) for exposure and reproduction details. No ratings or interpretations were collected from research participants.

The [Workshop letters](../examples/reading_cases.json) contain 20 complete, original, machine-authored fictional messages. Each of ten pairs uses a shared setting. The [manifest](../examples/reading_manifest.json) separates four explicit mechanisms from broader contextual questions. Its expectations are unreviewed. The [saved assessments](../examples/reading_v02.json) come from running v0.2 on these same texts. [Nine fabricated judgments](../examples/reading_reviews.json) exercise disagreement and missing coverage with two fictional identifiers. No participant supplied them. No private collection, external excerpt or live model result is included.

## Licensing

To the extent permitted by law, the contributors dedicate the original text and numeric fixtures in `commonlens/data/demo.json`, their text source in `scripts/build_demo.py`, the derived sample CSV and the additional fixtures above to the public domain under [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/). No third-party dataset is included. All other code and documentation are under the MIT license in `LICENSE`.

Imported datasets are not covered by this dedication. Their source rights and terms remain applicable.

