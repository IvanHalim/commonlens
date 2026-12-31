# What changes in these examples?

Use fresh output paths for each report. Run the [evaluation script](../scripts/evaluate_scenarios.py) from the checkout or work through [notebook 04](../notebooks/04_feed_and_inspection.ipynb).

```bash
python scripts/evaluate_scenarios.py --output outputs/scenarios.json
python -m unittest discover -s tests -p test_scenarios.py -v
```

The default command above covers synthetic examples. The sources, events, labels and panel counts are invented. The inspection results compare analyzer output with unreviewed expectations. No independent human judgments or live model results were available. Keep the JSON beside the original inputs. The [evaluation guide](evaluation.md) covers split exposure, fingerprints, denominators, optional review files and the model batch. These runs use no random seed.

## Published reading sample

The [v0.5 report and reproduction commands](public_reading.md) cover a separate selection of 32 distinct English texts across 16 GOV.UK documents and 13 first-listed organisations. There are no reference labels. Each document contributes two passages.

| Format | Completed empty | With findings | Abstained | Failed | Partial |
| --- | ---: | ---: | ---: | ---: | ---: |
| News stories | 8/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| Press releases | 8/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| Speeches | 8/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| Guidance | 8/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| Total | 32/32 | 0/32 | 0/32 | 0/32 | 0/32 |

[Analyzer 2](inspection.md#offline-scope) produced findings on 0/32 texts for each of support, choice and treatment. There were no spans to validate. With zero reviewers, zero responses and no live attempts, category matches, benign flags, paired quality comparisons and human support for explanations are unavailable. See the [original run](../examples/results/public_offline.json) and [case discussion](public_reading.md#cases-worth-checking). The remaining sections describe synthetic regressions only.

## Four places in a reading room feed

The [reading room corpus](../examples/reading_room.json) has 11 items. Ten meet the reader's relevance floor. Of those ten, four share an exact publisher label, six have the same supplied family and four lack family data. Three labels carry one repeated body (`register`, `annex`, `bulletin`). The differently worded `digest` supports the same proposal.

All rows request four posts for the same reader, query and filters. Each changes one assumption from default CommonLens. The last row compares only the cap on the smaller corpus. Relevance is the selected-item mean. HHI sums squared exact-source shares. Text is mean TF-IDF distance across selected pairs. Positions count known selected versus eligible topic–viewpoint pairs. Copies count selected repeats beyond the first. Changes count IDs that moved, entered or left the top four, so five changes can affect four slots. See [metric definitions](methodology.md).

| Run | Selected / eligible | Shortfall | Relevance | Sources | HHI | Text | Positions | Copies | Changes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Default | 4/10 | 0 | .793 | 4 | .250 | .772 | 3/4 | 1 | 0 |
| Relevance only | 4/10 | 0 | .878 | 3 | .375 | .288 | 2/4 | 2 | 5 |
| Exploration 0 | 4/10 | 0 | .845 | 4 | .250 | .453 | 2/4 | 2 | 4 |
| Exploration .90 | 4/10 | 0 | .735 | 4 | .250 | .960 | 4/4 | 0 | 2 |
| Hostility penalty 0 | 4/10 | 0 | .777 | 4 | .250 | .850 | 4/4 | 0 | 2 |
| Approval 0 or .15 | 4/10 | 0 | .793 | 4 | .250 | .772 | 3/4 | 1 | 0 |
| Approval .20 or 1 | 4/10 | 0 | .845 | 4 | .250 | .453 | 2/4 | 2 | 3 |
| Hide quality of `evening` | 4/10 | 0 | .789 | 4 | .250 | .779 | 2/4 | 1 | 3 |
| Hide hostility of `memo` | 4/10 | 0 | .777 | 4 | .250 | .850 | 4/4 | 0 | 2 |
| Hide position of `evening` | 4/10 | 0 | .789 | 4 | .250 | .779 | 2/3 | 1 | 3 |
| Hide quality for all morning proposals | 4/10 | 0 | .735 | 4 | .250 | .960 | 4/4 | 0 | 4 |
| Hide hostility for River Post | 4/10 | 0 | .777 | 4 | .250 | .850 | 4/4 | 0 | 2 |
| Raise quality of `rumor` to 1 | 4/10 | 0 | .735 | 4 | .250 | .960 | 4/4 | 0 | 2 |
| Raise hostility of `anger` to 1 | 4/10 | 0 | .838 | 4 | .250 | .474 | 2/4 | 2 | 4 |
| Narrow, default cap 3 | 4/5 | 0 | .851 | 3 | .375 | .498 | 1/1 | 2 | 5 |
| Narrow, source cap 1 | 3/5 | 1 | .913 | 3 | .333 | .024 | 1/1 | 2 | 1 |

- **Coverage can hide a weak argument.** The default order is `bulletin`, `anger`, `evening`, `annex`. At .90 exploration, `rumor` replaces `annex` at rank four. This adds a position but its call to close gives no support for the claim that visits have ceased.
- **Agreement on a count leaves room for different goals.** Both proposals cite 48 visits. Only `evening` proposes a funded late trial to measure unmet demand. Its fictional panel means are .09 and .05 with 20 ratings each. At approval weights 0, .10 (default) and .15 it ranks third. At .20 and 1 it falls outside the top four, `annex` moves up and `register` enters fourth. This transition depends on the fixture and requested length.
- **Selected coverage can hide concentrated gaps.** Masking quality for all five morning proposals removes 5/10 eligible labels but only 1/4 selected labels. The weak `rumor` enters fourth. Assigning it a questionable quality rating of 1 instead of .05 also brings it in, with different earlier ranks.
- **The rating matters even when the wording stays fixed.** Masking hostility for all four River Post items removes 4/10 eligible labels and 1/4 selected labels. The calm dehumanizing `memo` enters fourth, just as when the penalty is disabled. The angry payroll criticism stays second in both runs. Changing its supplied hostility alone from 0 to 1 pushes it out. These are stress tests of invented annotations.
- **Full coverage may offer no alternative.** The narrow corpus keeps only posts favoring mornings and the unrelated orchard post. Its TF-IDF vocabulary and denominator change. The default cap fills all four slots with one position. A cap of one per source leaves a vacancy.

The JSON `feed` rows link to their comparison row by `reference_run` and include both fingerprints, both orders, changed ranks, the rank of `evening` (null when absent), and eligible and selected missing counts. Apply `removed_ids` and `label_changes` to the referenced dataset to reconstruct each variation. No inspection result is used as a rating.

## Inspection coverage

### Workshop letters

Run the [supplied-material example](evaluation.md) or work through sections 9–11 of [notebook 04](../notebooks/04_feed_and_inspection.ipynb). These [20 complete fictional messages](../examples/reading_cases.json) and their [references](../examples/reading_manifest.json) are machine-authored. The writing pass knew the four supported patterns and prior v0.3 behavior. We fixed the wording, pairs and splits before scoring, then ran the historical v0.2 and v0.3 implementations and the current release. The v0.3 scanner, rubric and model prompt stayed unchanged. All published families are now exposed. Use new families for any later rule development.

**Within the four explicit patterns**, the unchanged v0.3 scanner matched all six expected categories. It abstained on five of six benign counterparts. On the four reserved pairs, every benign counterpart produced an abstention. This limits what zero benign flags can tell us.

| Group and implementation | Category detected | Benign flagged | Benign clear | Benign abstained | All abstentions | Exact spans |
|---|---:|---:|---:|---:|---:|---:|
| Explicit, v0.2 | 1/6 | 1/6 | 2/6 | 3/6 | 6/12 | 2/2 |
| Explicit, v0.3–v0.5 | 6/6 | 0/6 | 1/6 | 5/6 | 5/12 | 6/6 |
| Explicit reserved subset, v0.2 | 1/4 | 1/4 | 1/4 | 2/4 | 4/8 | 2/2 |
| Explicit reserved subset, v0.3–v0.5 | 4/4 | 0/4 | 0/4 | 4/4 | 4/8 | 4/4 |
| Broader relationships, each version | 0/4 | 0/4 | 4/4 | 0/4 | 0/8 | 0/0 |

There were 0/20 failures and 0/20 partial results for each scanner run. The reserved rows are subsets. The ten pairs comprise six explicit families and four broader families. Two explicit pairs and one broader pair are development cases. Each question group includes distinct reserved families. Mechanisms such as sincerity offered as proof recur across splits, while an accusation and its attributed counterpart stay together.

- In `clock-a`, a contraction and a separate paragraph with a quoted shelf label leave a tentative finding. The skeptical question in `clock-b` now produces an abstention. In `fund-b`, a later paragraph credits the opening accusation to the chair. The old flag becomes an abstention.
- The offline scanner finished all eight broader cases with no findings. It misses access to a kiln conditional on deleting criticism, unequal receipt rules for equal claims, public humiliation and blame used to dismiss a safety complaint. Their counterparts describe safety limits, different evidence, accountability and a separate incident review. There are no spans to check for this group.
- The [v0.2 file](../examples/reading_v02.json) contains actual saved scans. The contextual **group** is a set of passages. No live contextual model was run. The English results offer no estimate for mixed languages or ordinary reading collections.

#### Comparing separate judgments

The [fabricated review file](../examples/reading_reviews.json) exercises the importer with nine judgments on six unique texts. Fourteen items lack any review. The two fictional IDs disagree on treatment in `queue-a` and `sound-b`. None of these rows represents a human reviewer.

Both scanner versions match 1/4 fabricated positive readings, flag 0/4 benign readings and match the category of 1/1 uncertain reading. Of the four benign judgments, three have a completed assessment with no finding on that question. Two of those three assessments are wholly empty. The remaining benign judgment received an abstention. In `queue-a`, the treatment finding leaves the support question clear. See [judgment semantics](evaluation.md#importing-judgments) for matched IDs, disagreement and per-reviewer counts. This example tests the comparison logic only.

### Noticeboard comparison

The [54 passages](../examples/inspection_cases.json) and their [reference judgments](../examples/inspection_manifest.json) were machine-authored. We captured the [v0.2 assessments](../examples/inspection_v02.json) before changing the scanner. We used development families to refine the four existing English patterns, then opened the six reserved families after freezing analyzer v2. Both versions missed **all six reserved positives**. The development gains give no evidence of improvement on the reserved wording.

| Split and scanner | Expected category found | Benign flagged | Benign completed empty | Benign abstained | Uncertain flagged | All abstentions | Failed | Partial | Exact spans |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Development v0.2 | 2/14 | 2/14 | 8/14 | 4/14 | 0/7 | 16/35 | 0/35 | 0/35 | 4/4 |
| Development v0.3 | 10/14 | 0/14 | 8/14 | 6/14 | 0/7 | 12/35 | 0/35 | 0/35 | 10/10 |
| Reserved, each version | 0/6 | 0/6 | 6/6 | 0/6 | 0/5 | 0/17 | 0/17 | 0/17 | 0/0 |
| Combined v0.2 | 2/20 | 2/20 | 14/20 | 4/20 | 0/12 | 16/52 | 0/52 | 0/52 | 4/4 |
| Combined v0.3 | 10/20 | 0/20 | 14/20 | 6/20 | 0/12 | 12/52 | 0/52 | 0/52 | 10/10 |

Both versions completed every reserved passage with no findings. There were no spans to check there. The two additional development items are excluded from these denominators. `note-53` asks for external verification and `note-54` is in Indonesian. Neither is sent in a model batch.

| Question | Category detected v0.2 → v0.3 | Benign flagged v0.2 → v0.3 | Abstained v0.2 → v0.3 |
|---|---:|---:|---:|
| Support | 0/7 → 3/7 | 0/6 → 0/6 | 3/18 → 2/18 |
| Choice | 1/7 → 5/7 | 1/7 → 0/7 | 8/18 → 5/18 |
| Treatment | 1/6 → 2/6 | 1/7 → 0/7 | 5/16 → 5/16 |

- **Direct assertions.** The scanner now recognizes the contraction in `note-02` and the loyalty test following a question in `note-14`. It still misses a claim of neutrality offered as proof in `note-07`.
- **Scope.** In `note-13`, a treasurer's absence appears in a separate paragraph from a loyalty test. The new finding is tentative. In `note-26`, unrelated negation in the same paragraph still causes abstention.
- **Attribution.** In `note-22` and `note-30`, the text later attributes the accusation to a contractor or to a poster. Both old false flags became abstentions. The number of benign completed empty scans stayed the same.
- **Unfamiliar relationships.** The scanner misses the unequal expense rules in `note-39` and a ride to a clinic conditional on revealing private messages in `note-42`. The JSON lists every miss and benign flag by family, including failures to detect indirect pressure.

### Original regression fixtures

The [13 contrastive items](../examples/reasoning.json) test the [inspection rubric](inspection.md). The [scenario tests](../tests/test_scenarios.py) assert these development expectations. The [adapter and rule tests](../tests/test_inspection.py) separately exercise protocol errors, explicit consent, Unicode offsets and malformed responses.

| Capability | Cases | Observed behavior and gap |
|---|---|---|
| Support | `support`, `testimony`, `support-fragment` | Matches sincerity offered as proof. Leaves the log and value premise alone. Abstains on the slogan. |
| Choice | `choice`, `only`, `negation`, `choice-fragment` | Finds a direct loyalty test and a tentative headline. Abstains on negation and the fragment. |
| Treatment | `treatment`, `counterspeech`, `safety`, `treatment-fragment` | Matches a direct pest comparison. Abstains on attributed abuse and the fragment. No finding for anger about a broken handrail. |
| Same words across paragraphs | `roll`, `signup` | “If you sign, we will keep your seat” follows different conditions. The scanner misses the demand to withdraw questions in `roll`. The separate [authored sidecar](../examples/roll.assessment.json) illustrates one tentative reading with two exact spans. |
| Contextual request | Mock responses in adapter tests | Validates structured evidence and retains partial errors. Live interpretation quality is unknown. |

The offline scanner found the intended category in **4/5 positive cases**. It flagged **0/5 benign cases**, with two abstentions and three completed scans among those five. Overall it abstained on **5/13** items, including **3/3** insufficient fragments. There were **0/13** failures and **0/13** partial results. **4/4** returned spans were in bounds and matched the quoted words. The authored sidecar and mocks contribute no detections. Exact spans alone cannot establish correctness.

These examples offer no performance estimate for satire, informal English generally, code-switching, translations or other languages. All published families are now exposed. Use fresh families to evaluate subsequent changes. [Reader research](research_protocol.md) would separately assess interpretation, understanding and longer-term effects.
