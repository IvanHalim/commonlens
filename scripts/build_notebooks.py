"""Generate readable, reproducible tutorials. Run from any directory."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def markdown(text):
    return {"cell_type": "markdown", "metadata": {}, "source": text.strip().splitlines(keepends=True)}


def code(text):
    return {
        "cell_type": "code",
        "metadata": {},
        "source": text.strip().splitlines(keepends=True),
        "execution_count": None,
        "outputs": [],
    }


BOOT = """from pathlib import Path
import sys

# Works when Jupyter starts in the repository root or notebooks/.
root = Path.cwd()
if not (root / "commonlens" / "__init__.py").exists():
    root = root.parent
if str(root) not in sys.path:
    sys.path.insert(0, str(root))

from commonlens.data import load_demo
from commonlens.models import Options
from commonlens.ranking import Engine
from commonlens.experiment import compare, sweep
from commonlens.notebook_helpers import show_table, show_bars

dataset = load_demo()
engine = Engine(dataset)
profile = dataset.profile("curious")
print(dataset.metadata["description"])
"""


def write(name, cells):
    for i, cell in enumerate(cells):
        cell["id"] = f"cell-{i:03d}"
    document = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.10"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    destination = ROOT / "notebooks" / name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(document, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


write(
    "01_data_and_relevance.ipynb",
    [
        markdown(r"""# 01 · From declared interests to a feed

**Question:** What does it mean for a recommendation to be relevant?

This tutorial builds a transparent baseline from explicit interests and text similarity. It uses 60 original fictional posts, invented sources and authored scores. No result here is evidence about real audiences.

You will inspect the data contract, compute TF-IDF by hand, test the relevance formula, and see the limits of lexical matching. The core code uses only the Python standard library; Jupyter adds presentation."""),
        code(BOOT),
        markdown(r"""## 1. Inspect provenance before computing a score

Each item has a topic and a topic-specific perspective. A post about transit is not assigned a universal left/right identity. The demo's `quality` field means an authored evidence-and-reasoning signal, not factual accuracy.

The three anonymous audience panels are also fictional. Their labels are not political identities and their ratings were not collected from people."""),
        code("""first = dataset.items[0]
show_table(["Field", "Value"], [["id", first.id], ["topic", first.topic],
    ["perspective", first.viewpoint], ["source", first.source],
    ["annotation provenance", first.annotation_note]])
show_table(["Topic", "Posts", "Perspectives"], [[topic,
    sum(x.topic == topic for x in dataset.items),
    len({x.viewpoint for x in dataset.items if x.topic == topic})]
    for topic in dataset.topics])"""),
        markdown(r"""## 2. Build TF-IDF vectors

For term $t$ in document $d$, use logarithmic term frequency and smoothed inverse document frequency:

$$w_{t,d}=(1+\log c_{t,d})\left[1+\log\frac{1+N}{1+df_t}\right].$$

We divide by the vector's Euclidean norm. Similarity is then the dot product of two normalized vectors. A term absent from the corpus contributes nothing to a query. Empty queries have zero text similarity.

Titles appear twice in the indexed text. This is an explicit heuristic, not a learned parameter."""),
        code("""from commonlens.text import Tfidf, cosine, tokenize

tiny = Tfidf(["bus lane bus", "housing rent", "bus lane bus"])
show_table(["Comparison", "Cosine similarity"], [
    ["identical wording", round(cosine(tiny.vectors[0], tiny.vectors[2]), 3)],
    ["disjoint wording", round(cosine(tiny.vectors[0], tiny.vectors[1]), 3)],
    ["unknown query", round(cosine(tiny.vectors[0], tiny.transform("unseenword")), 3)]])
assert abs(cosine(tiny.vectors[0], tiny.vectors[2]) - 1) < 1e-10
print("Unicode tokens:", tokenize("Perumahan, transportasi, café"))"""),
        markdown(r"""## 3. Declare what you care about

The relevance proxy is:

$$r(u,i)=0.65\,I_u(topic_i)+0.35\,cos(q_u,d_i).$$

Topic interest is explicitly supplied on a 0–1 scale. It is **not** inferred from political identity, demographics, or clicks. The query is either the profile's default or a query supplied for this experiment.

These coefficients are design choices. A high score is not a measured probability of a click, learning, or satisfaction."""),
        code("""builder = dataset.profile("builder")
show_table(["Topic", "Declared interest"], list(builder.interests.items()))
scores = engine.relevances(builder)
top, pool = engine.rank("relevance", builder, k=6)
show_table(["Title", "Topic", "Relevance"], [[x.item.title, x.item.topic,
    round(x.relevance, 3)] for x in top])
assert all(0 <= value <= 1 for value in scores.values())"""),
        markdown(r"""## 4. Keep the comparison fair at candidate selection

All policies receive the same topic filter and minimum relevance threshold. A strict source cap applies only to CommonLens after candidate selection. It can shorten the final feed; the implementation does not quietly relax it.

An empty list of topics in the Python API means no topic restriction. The browser requires at least one checked topic to prevent an accidental empty selection from meaning all topics."""),
        code("""result = compare(dataset, profile_id="builder", k=6, topics=["ai_work"], query="worker training")
show_table(["Method", "Eligible posts", "Selected posts"], [
    [run["label"], run["metrics"]["candidate_count"], run["metrics"]["count"]]
    for run in result["runs"].values()])
assert len({run["metrics"]["candidate_count"] for run in result["runs"].values()}) == 1"""),
        markdown(r"""## 5. Treat unknown annotations as unknown

Missing quality provides no evidence bonus. Missing hostility produces no hostility penalty. Neither behavior proves a post is accurate or harmless, and missing labels can affect selection. Evaluation therefore reports annotation coverage alongside each mean.

The validator rejects non-finite numbers, out-of-range scores, duplicate item IDs and timestamps without a timezone."""),
        code("""from commonlens.models import Item

raw = first.to_dict()
raw.pop("quality")
raw.pop("hostility")
unknown = Item.from_dict(raw)
assert unknown.quality is None and unknown.hostility is None
print("Missing quality:", unknown.quality, "| Missing hostility:", unknown.hostility)
raw["quality"] = float("nan")
try:
    Item.from_dict(raw)
except ValueError as exc:
    print("Expected validation failure:", exc)"""),
        markdown(r"""## 6. Try an import

The CSV example contains six of the same fictional posts. JSON preserves profiles and audience ratings most directly. CSV requires seven content columns and accepts optional scores; omitted scores stay missing.

For real data, document redistribution rights and annotation methodology before using the results in a report."""),
        code("""from commonlens.data import load_dataset
imported = load_dataset(root / "examples" / "import_example.csv")
print("Imported:", len(imported.items), "posts")
print("Generated explicit-interest profile:", imported.profiles[0].to_dict())"""),
        markdown(r"""## Exercises and limits

1. Replace the query with synonyms that do not occur in the corpus. Observe the limitation of lexical similarity.
2. Try a query in Indonesian against this English corpus. Unicode tokenization is supported, but cross-language semantics are not.
3. Change a topic interest and inspect which items move. Check whether the explanation remains faithful.
4. Add an item with missing labels. Do not replace unknown values with a presumed neutral opinion.

**Next:** compare ranking objectives, inspect marginal score contributions, and measure exposure trade-offs."""),
    ],
)

write(
    "02_rankers_and_tradeoffs.ipynb",
    [
        markdown(r"""# 02 · Five ways to arrange the same information

**Question:** Can we broaden exposure without making a feed irrelevant or hostile?

We compare chronological order, an authored engagement proxy, relevance, a text-diversity baseline, and CommonLens. This is a descriptive experiment on a constructed fixture. The fixture intentionally contains some attention-grabbing hostile posts; it does not represent an unbiased sample of any platform."""),
        code(BOOT),
        markdown(r"""## 1. Understand the baselines

| Policy | Ordering rule |
|---|---|
| Chronological | Supplied publication time |
| Engagement proxy | Supplied 0–1 score; missing scores contribute zero |
| Relevance | Explicit-interest relevance proxy |
| Text diversity (MMR) | Greedy relevance plus lexical novelty |
| CommonLens | Greedy relevance, several forms of diversity, evidence and panel approval, minus supplied hostility |

MMR is implemented as $(1-\lambda)r + \lambda(1-\max cos)$, equivalent in ordering to the usual relevance-minus-redundancy form after adjusting the convention for $\lambda$. High exploration means more diversity here."""),
        code("""result = compare(dataset, k=12)
keys = ["mean_relevance", "unique_sources", "source_hhi", "unique_perspectives", "text_diversity", "mean_hostility"]
show_table(["Policy", *keys], [[name, *[round(run["metrics"][key], 3) for key in keys]]
    for name, run in result["runs"].items()])
show_bars({run["label"]: run["metrics"]["source_hhi"] for run in result["runs"].values()},
    "Source concentration (HHI); lower is more distributed")"""),
        markdown(r"""## 2. Decompose the CommonLens score

At selection step $s$, define text novelty $N$, unseen-source indicator $S$, and unseen topic–perspective indicator $V$ relative to posts already chosen:

$$score_s=(1-\lambda)r + \lambda(0.5N+0.25S+0.25V)+w_Q Q+w_B B-w_H H.$$

The first selection has text novelty 1. Unknown perspectives do not earn a perspective bonus. The greedy procedure is deterministic and breaks ties by item ID. It does **not** guarantee a globally optimal feed.

The source cap is a hard eligibility constraint at each selection step."""),
        code("""selected = result["runs"]["commonlens"]["items"][3]
print(selected["title"])
show_table(["Term", "Contribution"], [[key, round(value, 4)] for key, value in selected["components"].items()])
assert abs(sum(selected["components"].values()) - selected["score"]) < 1e-12
print("Total selection score:", round(selected["score"], 4))
for explanation in selected["explanations"]:
    print("•", explanation)"""),
        markdown(r"""## 3. Cross-audience approval is an illustrative proxy

For a post, retain supplied audience panels with at least `min_ratings` observations. With at least two supported panels, take the lowest panel mean and multiply it by supported-panel coverage. Otherwise the score is zero.

$$B=\min_{g\in G_{supported}}\bar{x}_g\cdot\frac{|G_{supported}|}{|G_{expected}|}.$$

This discourages treating one enthusiastic panel as broad approval. It does not implement Community Notes, infer groups from disagreement, or provide a statistical confidence bound. A large vote count alone cannot establish representativeness."""),
        code("""from dataclasses import replace
from commonlens.models import Rating
from commonlens.ranking import bridge_score

item = replace(dataset.items[0], ratings={"a": Rating(0.9, 10), "b": Rating(0.6, 10)})
score, coverage = bridge_score(item, ["a", "b", "c"])
print("Approval proxy:", round(score, 3), "| panel coverage:", round(coverage, 3))
assert abs(score - 0.4) < 1e-10
assert bridge_score(item, ["a"])[0] == 0"""),
        markdown(r"""## 4. Read several metrics together

Source HHI is $\sum_s p_s^2$. Text diversity is average pairwise $(1-cos)$. Perspective coverage is the fraction of eligible topic–perspective pairs represented. These metrics describe different things.

A feed can have many perspectives and still be hostile, misleading, repetitive, or irrelevant. A lower hostility annotation is not proof of a better argument. Means based on sparse labels require special care.

The relevance metric reuses a ranking input. It diagnoses how much of that proxy the experiment retains; it is not independent ground truth."""),
        code("""show_bars({run["label"]: run["metrics"]["mean_relevance"] for run in result["runs"].values()},
    "Mean relevance proxy; not measured satisfaction")
show_bars({run["label"]: run["metrics"]["mean_hostility"] for run in result["runs"].values()},
    "Mean authored hostility annotation; fictional corpus")"""),
        markdown(r"""## 5. Sweep exploration instead of selecting one flattering setting

Hold the other weights, source cap and candidate filters fixed. Sweep exploration and inspect the full trade-off. These weights are not probabilities, and the total score is not restricted to 0–1.

There is no theorem that every metric improves monotonically. Check where the text-diversity baseline has more sources than CommonLens."""),
        code("""rows = sweep(dataset, k=12)
show_table(["Exploration", "Relevance", "Sources", "Perspectives", "Hostility"], [
    [row["exploration"], round(row["mean_relevance"], 3), row["unique_sources"],
     row["unique_perspectives"], round(row["mean_hostility"], 3)] for row in rows])"""),
        markdown(r"""## 6. Test ablations and hard constraints

An ablation removes a component to inspect its effect. Here we disable the hostility penalty, then remove every extra term and source cap. The fully neutralized CommonLens ordering must match the relevance baseline. That is a useful correctness property, not evidence of societal benefit."""),
        code("""without_hostility = compare(dataset, options=Options(hostility_penalty=0))
show_table(["Setting", "Relevance", "Hostility"], [
    ["default", result["runs"]["commonlens"]["metrics"]["mean_relevance"], result["runs"]["commonlens"]["metrics"]["mean_hostility"]],
    ["no hostility penalty", without_hostility["runs"]["commonlens"]["metrics"]["mean_relevance"], without_hostility["runs"]["commonlens"]["metrics"]["mean_hostility"]]])
neutral = Options(exploration=0, evidence_weight=0, bridge_weight=0, hostility_penalty=0, source_cap=0)
a, _ = engine.rank("commonlens", profile, options=neutral)
b, _ = engine.rank("relevance", profile, options=neutral)
assert [x.item.id for x in a] == [x.item.id for x in b]
print("Neutralization property passed.")"""),
        code("""strict = compare(dataset, k=20, options=Options(source_cap=1))
print("Requested:", 20, "| returned:", strict["runs"]["commonlens"]["metrics"]["count"])
print(*strict["warnings"], sep="\\n")"""),
        markdown(r"""## Exercises and next evidence

1. Repeat the sweep for each interest profile and a single topic.
2. Randomly mask annotations. Observe how missing labels change both ranking and reported means.
3. Replace one source with multiple aliases. Why is source diversity vulnerable to gaming?
4. Remove low-quality content from **all** candidate pools before comparison. Distinguish a quality constraint from a viewpoint quota.

Before making real-world claims, use a held-out, documented corpus and independent usefulness ratings. A human study needs a pre-specified outcome and a design that separates the ranking effect from the content pool."""),
    ],
)

write(
    "03_feedback_loops_and_research_design.ipynb",
    [
        markdown(r"""# 03 · Feedback loops without pretending to predict people

**Question:** How much of an apparent echo-chamber effect comes from assumptions about feedback?

We simulate reinforcement of **topic interests**, not political beliefs. The purpose is to understand sensitivity and implementation, not to demonstrate depolarization. Real user preferences can respond in ways this model does not represent."""),
        code(BOOT),
        markdown(r"""## 1. Write the behavior rule before looking at results

Each round shows up to 12 posts. A hypothetical reader abandons the session with probability 0.2. Otherwise the click weight for item $i$ at zero-indexed rank $j$ is:

$$w_i=\frac{0.05+I_{original}(topic_i)+0.25\,engagement_i}{(j+1)^{0.3}}.$$

After a click on topic $t$, the recommender's interest estimate updates by:

$$I'=(1-\alpha)I+\alpha\,onehot(t).$$

Original interests remain fixed in the click rule. Estimated interests feed back into ranking. Repeated exposure is allowed. The minimum relevance floor is zero for this simulation; all other default options are recorded in the output."""),
        code("""from commonlens.simulation import simulate
toy = simulate(dataset, profile_id="curious", rounds=25, seed=42, reinforcement=0.15)
print(toy["limitations"])
show_table(["Policy", "Final interest HHI", "Cumulative exposure HHI", "Topics exposed"], [
    [policy, round(trace[-1]["interest_hhi"], 3), round(trace[-1]["exposure_topic_hhi"], 3), trace[-1]["exposed_topics"]]
    for policy, trace in toy["traces"].items()])"""),
        markdown(r"""## 2. Inspect the trajectory

Topic HHI measures concentration of a probability distribution. A user becoming focused on one topic is not necessarily undesirable: sustained learning also involves focus. This simulation makes no welfare judgment about that concentration.

Compare several time points instead of selecting a favorable final snapshot."""),
        code("""show_table(["Round", "Engagement interest HHI", "Relevance interest HHI", "CommonLens interest HHI"], [
    [turn, *[round(toy["traces"][policy][turn-1]["interest_hhi"], 3)
    for policy in ("engagement", "relevance", "commonlens")]] for turn in (1, 5, 10, 15, 20, 25)])
show_bars({policy: trace[-1]["exposure_topic_hhi"] for policy, trace in toy["traces"].items()},
    "Toy cumulative topic concentration, seed 42")"""),
        markdown(r"""## 3. Vary assumptions and seeds

The reinforcement coefficient is a modeling assumption. Repeat several seeds and compare the zero-feedback case to a stronger-feedback case. Shared seeds give reproducible random draws, not proof that two policies exposed the same reader to equivalent experiences.

Min/max ranges below are sensitivity summaries from a few synthetic runs. They are not confidence intervals for a population."""),
        code("""sensitivity = []
for alpha in (0.0, 0.15, 0.5):
    results = [simulate(dataset, rounds=12, seed=seed, reinforcement=alpha) for seed in (7, 21, 42)]
    for policy in ("engagement", "relevance", "commonlens"):
        values = [run["traces"][policy][-1]["interest_hhi"] for run in results]
        sensitivity.append([alpha, policy, round(sum(values)/len(values), 3), round(min(values), 3), round(max(values), 3)])
show_table(["Reinforcement", "Policy", "Mean final HHI", "Min", "Max"], sensitivity)"""),
        markdown(r"""## 4. Test a model invariant

With zero reinforcement, the interest estimate must remain unchanged even when the recommended content and sampled clicks differ. Each update must preserve probability mass. These are functional correctness checks."""),
        code("""zero = simulate(dataset, rounds=5, reinforcement=0, seed=12)
for trace in zero["traces"].values():
    assert all(row["interest_weights"] == trace[0]["interest_weights"] for row in trace)
for trace in toy["traces"].values():
    assert all(abs(sum(row["interest_weights"].values()) - 1) < 1e-10 for row in trace)
assert toy == simulate(dataset, profile_id="curious", rounds=25, seed=42, reinforcement=0.15)
print("Zero-reinforcement, probability-mass and reproducibility checks passed.")"""),
        markdown(r"""## 5. Move from a demo to a research question

Separate three levels of evidence:

| Level | What it can support |
|---|---|
| Offline ranking | Differences in exposure on the evaluated corpus |
| Toy simulation | Consequences of explicitly stated behavior assumptions |
| Human study | Measured outcomes for the recruited participants under the study design |

The browser's usefulness buttons are convenience feedback. Users self-select posts and can rate the same item after seeing several feeds. That feedback is not a randomized comparison of algorithms.

For a later study, define a primary outcome such as delayed usefulness or understanding of a specific argument. Randomize exposure with informed participation, separate factual understanding from agreement, and pre-specify the analysis. Report attrition and uncertainty. See `docs/research_protocol.md`."""),
        markdown(r"""## 6. Preserve the experiment recipe

Comparison exports include the full request, algorithm version, dataset metadata and a SHA-256 content fingerprint. Keep the dataset alongside the recipe. A fingerprint identifies bytes and annotations; it does not establish their truth.

The following writes one optional local output directory, ignored by Git."""),
        code("""import json
output = root / "outputs"
output.mkdir(exist_ok=True)
(output / "notebook-simulation.json").write_text(json.dumps(toy, indent=2), encoding="utf-8")
recipe = compare(dataset, profile_id="curious")
(output / "notebook-comparison.json").write_text(json.dumps(recipe, indent=2), encoding="utf-8")
print("Saved reproducible recipes in", output.name)"""),
        markdown(r"""## Follow-up experiments

1. Separate topic focus from source concentration. They are different feedback loops.
2. Add creator adaptation only after stating how creators choose what to publish.
3. Use an independently annotated real corpus and compare missing-label sensitivity.
4. Examine whether your definition of constructive content suppresses legitimate disagreement or anger.

CommonLens is a tool for asking better questions about recommendation. Favor a clear negative result over a positive result that only reflects the assumptions built into the simulator."""),
    ],
)
print("Created three Jupyter walkthroughs.")
