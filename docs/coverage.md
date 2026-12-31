# What changes in these examples?

Run the [evaluation script](../scripts/evaluate_scenarios.py) from the checkout or work through [notebook 04](../notebooks/04_feed_and_inspection.ipynb).

```bash
python scripts/evaluate_scenarios.py --output outputs/scenarios.json
python -m unittest discover -s tests -p test_scenarios.py -v
```

Both corpora are original English development fixtures. The sources, events, labels, panel counts and expected interpretations are invented. We designed the cases alongside the rules and ran them offline. There was no independent review, held-out split, random sampling or live model evaluation. The JSON includes the expectations, per-item assessments, ranking requests, reference and selected orders, changed ranks, fingerprints and versions. These runs use no random seed.

## Four places in a reading room feed

The [reading room corpus](../examples/reading_room.json) has 11 items. Ten meet the reader's relevance floor. Of those ten, four share an exact publisher label, six have the same supplied family and four lack family data. Three labels carry one repeated body (`register`, `annex`, `bulletin`). The differently worded `digest` supports the same proposal.

All rows request four posts. Each changes just the named setting or label from default CommonLens, except the separate narrow corpus. Relevance is the selected-item mean. HHI sums squared exact-source shares. Text is mean TF-IDF distance across selected pairs. Positions count known selected versus eligible topic–viewpoint pairs. Copies count selected repeats beyond the first. Changes count IDs that moved, entered or left the top four, so five changes can affect four slots. See [metric definitions](methodology.md).

| Run | Selected / eligible | Shortfall | Relevance | Sources | HHI | Text | Positions | Copies | Changes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Default | 4/10 | 0 | .793 | 4 | .250 | .772 | 3/4 | 1 | 0 |
| Relevance only | 4/10 | 0 | .878 | 3 | .375 | .288 | 2/4 | 2 | 5 |
| Exploration 0 | 4/10 | 0 | .845 | 4 | .250 | .453 | 2/4 | 2 | 4 |
| Exploration .90 | 4/10 | 0 | .735 | 4 | .250 | .960 | 4/4 | 0 | 2 |
| Hostility penalty 0 | 4/10 | 0 | .777 | 4 | .250 | .850 | 4/4 | 0 | 2 |
| Approval weight 1 | 4/10 | 0 | .845 | 4 | .250 | .453 | 2/4 | 2 | 3 |
| Hide quality of `evening` | 4/10 | 0 | .789 | 4 | .250 | .779 | 2/4 | 1 | 3 |
| Hide hostility of `memo` | 4/10 | 0 | .777 | 4 | .250 | .850 | 4/4 | 0 | 2 |
| Hide position of `evening` | 4/10 | 0 | .789 | 4 | .250 | .779 | 2/3 | 1 | 3 |
| Narrow, source cap 1 | 3/5 | 1 | .913 | 3 | .333 | .024 | 1/1 | 2 | 1 |

- **Coverage can hide a weak argument.** The default order is `bulletin`, `anger`, `evening`, `annex`. At .90 exploration, `rumor` replaces `annex` at rank four. This adds a position but its call to close gives no support for the claim that visits have ceased.
- **Agreement on a count leaves room for different goals.** The register and the evening proposal both cite 48 visits. Only `evening` proposes a funded late trial to measure unmet demand. Its panel means are .09 and .05, each with 20 fictional ratings. Raising approval weight to 1 or hiding its evidence or perspective label displaces it.
- **A missing input matters.** With no penalty or no hostility annotation, the calm dehumanizing `memo` enters at rank four. The angry payroll criticism stays second in both runs. The courteous pressure in `loyalty` carries a questionable zero hostility label. An inspection leaves that ranking input untouched.
- **Full coverage may offer no alternative.** The narrow corpus keeps only posts favoring mornings and the unrelated orchard post. The source cap leaves one vacancy. Changes here use the default ranking on that same smaller corpus as reference. Its TF-IDF vocabulary and denominator differ from the other rows.

## Inspection coverage

The [13 contrastive items](../examples/reasoning.json) test the [inspection rubric](inspection.md). The [scenario tests](../tests/test_scenarios.py) assert these development expectations. The [adapter and rule tests](../tests/test_inspection.py) separately exercise protocol errors, explicit consent, Unicode offsets and malformed responses.

| Capability | Cases | Observed behavior and gap |
|---|---|---|
| Support | `support`, `testimony`, `support-fragment` | Matches sincerity offered as proof. Leaves the log and value premise alone. Abstains on the slogan. |
| Choice | `choice`, `only`, `negation`, `choice-fragment` | Finds a direct loyalty test and a tentative headline. Abstains on negation and the fragment. |
| Treatment | `treatment`, `counterspeech`, `safety`, `treatment-fragment` | Matches a direct pest comparison. Abstains on attributed abuse and the fragment. No finding for anger about a broken handrail. |
| Same words across paragraphs | `roll`, `signup` | “If you sign, we will keep your seat” follows different conditions. The scanner misses the demand to withdraw questions in `roll`. The separate [authored sidecar](../examples/roll.assessment.json) illustrates one tentative reading with two exact spans. |
| Contextual request | Mock responses in adapter tests | Validates structured evidence and retains partial errors. Live interpretation quality is unknown. |

The offline scanner found the intended category in **4/5 positive cases**. It flagged **0/5 benign cases**, with two abstentions and three completed scans among those five. Overall it abstained on **5/13** items, including **3/3** insufficient fragments. There were **0/13** failures and **0/13** partial results. **4/4** returned spans were in bounds and matched the quoted words. The authored sidecar and mocks contribute no detections. Exact spans alone cannot establish correctness.

These counts describe English examples selected for development. Informal language, satire, code-switching, translations and other languages have no performance estimate. A later evaluation should keep template families together when splitting data, collect independent interpretations and report disagreement. [Reader research](research_protocol.md) would separately assess understanding and longer-term effects.
