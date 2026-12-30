# Methodology

This document describes implemented behavior, not an effectiveness claim.

## Candidate selection and relevance

All five policies use the same corpus, requested topics and relevance floor. Corpus-wide TF-IDF is fit over title (twice), body and topic text. Tokenization uses Unicode letters and a small English stop-word list. There is no stemming, semantic embedding or cross-language alignment.

For a term with count `c` and document frequency `df`, unnormalized weight is `(1 + log(c)) × (1 + log((1 + N) / (1 + df)))`. Vectors are L2-normalized. The query vector uses the same vocabulary and IDF weights. Unknown query terms have no weight.

Relevance is `0.65 × declared_topic_interest + 0.35 × cosine(query, item)`. Explicit query text replaces the preset query. It does not change the declared topic interests. An empty query yields zero text similarity. This is a designed score, not a predicted click probability.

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

Use multiple metrics and inspect examples. No composite "health score" is presented.

## Simulation

The simulator holds the original interest distribution fixed for click propensity while updating the recommender's estimated topic interests. It allows repeated exposure across rounds and has no creator adaptation or network formation. A session is abandoned with probability 0.2. Otherwise sampling weights combine original interest, a 0.25 engagement-proxy term, a 0.05 floor and rank discount `(rank + 1)^0.3`.

After a click, `interest_next = (1 − alpha) × interest + alpha × one_hot(clicked_topic)`. The estimates remain a probability distribution. The simulation uses relevance floor zero to avoid an implicit threshold changing the accessible topic set. All assumptions, seed and options are exported.

This is a sensitivity model of topic reinforcement, not a psychological model or causal analysis of polarization. A policy's apparent advantage can be an artifact of the stipulated behavior rule. Use multiple seeds and parameter settings.

## Research context

- [Bridging Systems: Open Problems for Countering Destructive Divisiveness across Ranking, Recommenders, and Governance](https://arxiv.org/abs/2301.09976) provides research context for ranking that aims to support understanding across divides.
- [Engagement, User Satisfaction, and the Amplification of Divisive Content on Social Media](https://knightcolumbia.org/research/engagement-user-satisfaction-and-the-amplification-of-divisive-content-on-social-media) motivates separating engagement, stated preferences and hostility.
- [Exposure to opposing views on social media can increase political polarization](https://pubmed.ncbi.nlm.nih.gov/30154168/) illustrates why exposure to disagreement is not equivalent to constructive understanding.

These works motivate questions; CommonLens does not reproduce their experiments or claim their findings as validation of its implementation. No external music, posts, articles or user data are bundled.

