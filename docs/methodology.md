# Methodology

This document describes implemented behavior and the limits of the evidence for it.

## Candidate selection and relevance

All five policies use the same corpus, requested topics and relevance floor. Corpus-wide TF-IDF is fit over title (twice), body and topic text. Tokenization uses Unicode letters and a small English stop-word list. There is no stemming, semantic embedding or cross-language alignment.

For a term with count `c` and document frequency `df`, unnormalized weight is `(1 + log(c)) × (1 + log((1 + N) / (1 + df)))`. Vectors are L2-normalized. The query vector uses the same vocabulary and IDF weights. Unknown query terms have no weight.

Relevance is `0.65 × declared_topic_interest + 0.35 × cosine(query, item)`. Explicit query text replaces the preset query. It does not change the declared topic interests. An empty query yields zero text similarity. This is a designed score, not a predicted click probability.

The floor includes items at the threshold. Exploration never overrides it. Setting the floor to zero can make unrelated posts eligible. At maximum exploration the relevance term in greedy selection vanishes, though filtering still applies. A shortage leaves empty slots. No policy requires an opposing position, ideological balance or agreement with a majority.

## Baselines

- Chronological sorts by timezone-aware publication timestamp descending.
- Engagement sorts by the supplied proxy descending. Missing values contribute zero.
- Relevance sorts by the relevance proxy descending.
- MMR greedily maximizes `(1 − exploration) × relevance + exploration × text_novelty`, where novelty is `1 − maximum cosine to a previously chosen post`. The first choice has novelty 1.

Ties use item ID ascending. Baselines do not use CommonLens's source cap or extra annotation weights. The shared relevance floor does apply to every policy; this is not an exact reconstruction of a platform's chronological or engagement feed.

## CommonLens

At each step, among remaining eligible posts:

```text
score = (1 − exploration) × relevance
      + exploration × (0.50 × text_novelty
                     + 0.25 × unseen_source
                     + 0.25 × unseen_topic_perspective)
      + evidence_weight × quality_annotation
      + bridge_weight × cross_audience_approval
      − hostility_penalty × hostility_annotation
```

`unseen_source` is 1 if the exact source label has not appeared in the selected feed. `unseen_topic_perspective` is 1 if the supplied `(topic, viewpoint)` pair has not appeared; `unspecified` never earns this bonus. Different spellings or aliases of a source are not resolved automatically.

Cross-audience approval requires at least two expected panels with counts at least `min_ratings`. Its value is the lowest supported-panel mean times the fraction of expected panels supported. If fewer than two panels qualify, it is zero. It is a simple conservative proxy; it is not a confidence bound and does not infer whether panels normally disagree.

The source cap excludes a post once that exact source reaches its limit. Zero disables the cap. The system never silently relaxes the cap. If it cannot fill a feed, the export and interface report the shortfall.

All contributions are returned before rounding. The browser displays rounded values. Selection scores for different policies have different scales; chronological scores are Unix timestamps. Do not compare score magnitudes between methods.

Default weights:

| Setting | Value |
|---|---:|
| Exploration | 0.35 |
| Evidence weight | 0.15 |
| Hostility penalty | 0.25 |
| Cross-audience weight | 0.10 |
| Minimum relevance | 0.05 |
| Source cap | 3 |
| Minimum ratings per supported panel | 5 |

These are illustrative defaults, not trained or validated operating points. Weights are not probabilities; the combined score may be below zero or above one. Greedy selection is heuristic and not a global optimum.

## Comparing settings

Each comparison runs default CommonLens with the same corpus, interest profile, effective query, topics, relevance floor and requested length as the selected policy. All other baseline settings use the defaults above. A changed position is a difference between the two actual lists, including entries and exits. A change count can exceed the number of slots. To study a specific weight, move just that control and compare CommonLens with its baseline. A contribution reports the value at one step. Changing that weight may change earlier selections, novelty and later cap constraints.

Source spelling, vocabulary and the position an argument takes can vary independently. The same factual premise can motivate different proposals. A minority position remains eligible even with low audience approval. The panel proxy has no representative sampling assumption or confidence interval. See the [reading room examples](coverage.md) for what happens when a strong proposal receives low approval or a missing annotation.

The [sensitivity runs](coverage.md#four-places-in-a-reading-room-feed) vary approval weight with the same corpus, interests, filters and four requested slots. Read the proposal's rank or absence alongside changes in relevance, repetition and coverage. Other runs mask annotations for a whole source or position, or change a single supplied rating. Compare eligible and selected missingness separately. These inputs can change which items get exposure even when every word stays fixed. Removing proposals also changes the TF-IDF vocabulary and the set of available positions. Compare cap settings on that reduced corpus against its own default.

Hostility is a supplied label for attacks such as contempt directed at people. Neither anger nor criticism of beliefs, policies, institutions or conduct incurs a direct penalty. Rewording can still change TF-IDF scores. Neither the offline scanner nor a model updates any ranking annotation, even when a reader accepts a finding. The [inspection rubric](inspection.md) addresses reasoning and pressure in context. It makes no determination about the author or audience.

## Missing data

Missing quality and hostility values add zero to their respective terms. This gives no evidence bonus and no hostility penalty. It can advantage unannotated hostile posts relative to annotated ones; inspect missingness and test sensitivity. Missing annotations are excluded from the corresponding reported means, with coverage reported separately. An empty feed has missing (`null`) means rather than fabricated zeros.

Missing panel approval produces no approval bonus. A zero approval proxy can mean insufficient data, not disapproval. Perspective coverage excludes unknown perspectives and is accompanied by perspective annotation coverage.

## Metrics

| Metric | Definition | Limit |
|---|---|---|
| Mean relevance | Mean relevance proxy of selected items | Reuses a ranking input; not independent validation |
| Unique sources | Number of distinct exact source labels | Vulnerable to source aliases and coordinated publishing |
| Source HHI | Sum of squared source exposure shares | Lower concentration is not automatically better information |
| Source evenness | Source entropy divided by `log(feed length)`; zero for length ≤ 1 | A descriptive normalization, not a welfare metric |
| Unique topics | Distinct selected topics | Sustained topic focus can be useful |
| Unique perspectives | Distinct known `(topic, viewpoint)` pairs | Depends on the supplied taxonomy |
| Perspective coverage | Selected pairs divided by eligible known pairs | Sensitive to taxonomy granularity and candidate filtering |
| Text diversity | Mean pairwise `1 − cosine` | Lexical diversity is not argument diversity |
| Evidence / hostility means | Means over supplied nonmissing annotations | Depends on rubric, annotators and missingness |
| Annotation coverage | Fraction with a nonmissing annotation | Coverage does not establish annotation quality |
| Mean bridge proxy | Mean calculated cross-audience approval | Depends on panel composition and support threshold |
| Shortfall | Requested length minus selected count | Check eligible count and the exact-source cap separately |
| Repetition | Number of posts beyond the first per normalized text group in the pool or selection | A repeated text can appear under multiple labels |
| Family counts | Posts with each supplied source-family label, separately for eligible and selected posts | Unknown families are counted as missing and never merged |
| Missing labels | Number of posts in each group lacking quality, hostility, viewpoint, source family or any ratings | A supplied panel can still fall below the minimum count |

For repetition only, take the body, falling back to the title when the body is empty. Apply Unicode case folding and collapse runs of whitespace to one space. Preserve punctuation. The resulting groups and source-family labels never change rank or source caps. They establish neither ownership nor independence, corroboration, intent or coordination.

Perspective counts exclude `unspecified`. If no eligible label exists, perspective coverage is undefined. A feed covering one of one available positions has full coverage but offers no labeled alternative. Text distance averages the `n × (n − 1) / 2` unordered selected pairs and is undefined for fewer than two posts. HHI and means are undefined for empty feeds. Counts and missingness in the feed summary distinguish these cases.

Use multiple metrics and inspect examples. No composite "health score" is presented.

## Inspection evidence

The [evaluation](evaluation.md) pairs v0.2 assessments with fresh scans of the same text under the [reading rubric](inspection.md). It separates the original regression examples, synthetic development families and families reserved until the scanner was frozen. All these passages and results have now been examined. Use fresh families for later tests of generalization.

An exact span establishes where the quoted words appear. A category match means at least one retained finding has the expected category. Both checks can pass even if the explanation misreads a speaker. Count completed empty scans of benign cases separately from abstentions, failures and skips. Keep uncertain references visible and report flags on them separately. The [coverage table](coverage.md#inspection-coverage) describes agreement with unreviewed expectations. Independent interpretations and [reader outcomes](research_protocol.md) require separate evidence.

The [Workshop letters](coverage.md#workshop-letters) keep two questions separate. Fresh explicit cases check the same four mechanisms in new settings. Broader cases ask about relationships a contextual model could interpret. The word “contextual” on a group never identifies an analyzer run. A paired comparison uses only the IDs attempted by both methods on the same text versions. Within reviewer comparisons, a benign judgment covers only the specified question. Several readings of one item add judgments without adding texts. Missing judgments contribute no decisions. Disagreement stays visible.

## Simulation

The simulator holds the original interest distribution fixed for click propensity while updating the recommender's estimated topic interests. It allows repeated exposure across rounds and has no creator adaptation or network formation. A session is abandoned with probability 0.2. Otherwise sampling weights combine original interest, a 0.25 engagement-proxy term, a 0.05 floor and rank discount `(rank + 1)^0.3`.

After a click, `interest_next = (1 − alpha) × interest + alpha × one_hot(clicked_topic)`. The estimates remain a probability distribution. The simulation uses relevance floor zero to avoid an implicit threshold changing the accessible topic set. All assumptions, seed and options are exported.

This is a sensitivity model of topic reinforcement, not a psychological model or causal analysis of polarization. A policy's apparent advantage can be an artifact of the stipulated behavior rule. Use multiple seeds and parameter settings.

## Research context

- [Bridging Systems: Open Problems for Countering Destructive Divisiveness across Ranking, Recommenders, and Governance](https://arxiv.org/abs/2301.09976) provides research context for ranking that aims to support understanding across divides.
- [Engagement, User Satisfaction, and the Amplification of Divisive Content on Social Media](https://knightcolumbia.org/research/engagement-user-satisfaction-and-the-amplification-of-divisive-content-on-social-media) motivates separating engagement, stated preferences and hostility.
- [Exposure to opposing views on social media can increase political polarization](https://pubmed.ncbi.nlm.nih.gov/30154168/) illustrates why exposure to disagreement is not equivalent to constructive understanding.

These works motivate questions; CommonLens does not reproduce their experiments or claim their findings as validation of its implementation. No external music, posts, articles or user data are bundled.

