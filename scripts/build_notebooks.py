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
write(
    "04_feed_and_inspection.ipynb",
    [
        markdown(r"""# 04 · Who gets a seat?

**Can a feed draw on more sources and still repeat one proposal?** Start with the original demo, then follow a fictional debate over a reading room's opening hours. You will trace a change in rank, examine the labels behind it, and inspect a passage the offline scanner misses. Then reopen a session and examine disagreement on a new collection.

Run the cells in order from the project checkout. Sections 1–11 use fictional examples. Section 12 replays a separate sample of published writing. If you plan to review it blind, return your first reading before opening this notebook. No account, model download or external request is involved."""),
        code(BOOT),
        markdown(r"""## 1. Count what a reader could see

A source is an exact publisher label. A perspective here is a supplied position on one topic. Two items with different wording can make the same recommendation. The eligible pool supplies the denominator for perspective coverage.

Try predicting which policy concentrates exposure most. HHI squares each source's fraction of the selected posts, then adds the squares. A single source gets 1. Four equally represented sources get 0.25."""),
        code("""demo = compare(dataset, profile_id=profile.id, k=12)
show_bars({run["label"]: run["metrics"]["source_hhi"] for run in demo["runs"].values()},
          "Source concentration across 12 selected posts")
for run in demo["runs"].values():
    m = run["metrics"]
    print(run["label"], "covers", m["unique_perspectives"], "of",
          m["available_perspectives"], "eligible positions")"""),
        markdown(r"""## 2. Look inside a smaller corpus

The reader declares interest in opening hours. The orchard post has a high engagement label but no relevant topic or query terms. A shortage will leave a slot empty before admitting an ineligible post.

All sources, scores and panel counts are fictional. Even the register and payroll sheet exist only in these examples."""),
        code("""from commonlens.data import load_dataset

examples = root / "examples"
room = load_dataset(examples / "reading_room.json")
by_id = {item.id: item for item in room.items}
experiment = compare(room, k=4, options=Options(exploration=0.90))
baseline = experiment["baseline"]
eligible = baseline["metrics"]["eligible"]
selected = baseline["metrics"]["selected"]
print(room.metadata["description"])
print(len(room.items), "items,", eligible["count"], "eligible,", selected["count"], "selected")
print("Source counts in pool", eligible["sources"])
print("Supplied family counts", eligible["families"], "• missing", eligible["missing"]["source_family"])
print("Dataset fingerprint", experiment["dataset_fingerprint"])
show_table(["Position on hours", "Eligible", "Selected by default"],
           [[p["viewpoint"], p["count"], sum(x["viewpoint"] == p["viewpoint"] for x in baseline["items"])]
            for p in eligible["perspectives"]])"""),
        markdown(r"""### How many times did the register appear?

Look at the bodies of three posts from different source labels. Case folding and collapsing whitespace reveal copies. The fourth uses other words for the same supplied position. A source family is shown only where the dataset supplies one. Neither source labels nor repeated wording establish independent corroboration or intent."""),
        code("""copies = eligible["duplicates"][0]
show_table(["ID", "Publisher", "Position", "Body"],
           [[key, by_id[key].source, by_id[key].viewpoint, by_id[key].body] for key in [*copies, "digest"]])
print(eligible["repeated"], "extra copies across", eligible["count"], "eligible items")
print(selected["repeated"], "extra copy across", selected["count"], "selected items")"""),
        markdown(r"""## 3. Turn exploration up

Compare the default CommonLens ranking to 90% exploration on the same candidates. Mean relevance measures the average declared-interest and query proxy in each selection. Text diversity averages TF-IDF distance over the six unordered pairs of four selections. The position count uses known topic and viewpoint labels.

A dash in the rank table means the item falls outside that feed's first four slots."""),
        code("""exploring = experiment["runs"]["commonlens"]
assert exploring["metrics"]["eligible"] == eligible

def summary(name, metrics):
    m = metrics
    return [name, round(m["mean_relevance"], 3), m["unique_sources"], round(m["source_hhi"], 3),
            round(m["text_diversity"], 3), f'{m["unique_perspectives"]}/{m["available_perspectives"]}',
            m["selected"]["repeated"]]

headers = ["Run", "Relevance", "Sources", "HHI", "Text diversity", "Positions", "Extra copies"]
show_table(headers, [summary(name, run["metrics"]) for name, run in [
    ("Relevance only", experiment["runs"]["relevance"]), ("Default", baseline), ("90%", exploring)]])
show_table(["ID", "Default rank", "New rank"],
           [[c["id"], c["before"] or "—", c["after"] or "—"] for c in exploring["changes"]])"""),
        markdown(r"""### Read the post that entered

Each contribution is a term at one greedy selection step. Earlier choices determine later novelty. The two realized runs show what changed when we moved the slider. A single term cannot tell us where an item would finish if we removed that term.

The final slot now adds a new supplied position. Read its supporting words before deciding how useful that was."""),
        code("""last = exploring["items"][-1]
print("Left the top four •", by_id["annex"].body)
print(last["id"], "•", last["body"])
show_table(["Term at rank 4", "Contribution"],
           [[key, round(value, 4)] for key, value in last["components"].items()])
assert abs(sum(last["components"].values()) - last["score"]) < 1e-12
print("Supplied evidence label", last["quality"])"""),
        markdown(r"""## 4. Change one assumption at a time

The lone proposal for a funded evening trial accepts the morning count. It prioritizes unmet demand. Both fictional panels assign it low approval. Their lowest supported mean contributes to a ranking bonus. This gives no confidence interval or estimate of public opinion.

Compare five approval weights. When does the late trial leave the top four? Check that each run uses the same corpus and eligible pool. Repeated wording and the unsupported call for closure are separate limits of this example."""),
        code("""from scripts.evaluate_scenarios import feed_scenarios

cases = feed_scenarios(room)
print(by_id["evening"].body)
print("Panel inputs", by_id["evening"].ratings)
weights = ["approval_0", "default", "approval_15", "approval_20", "approval_100"]
rows = []
for name in weights:
    run = cases[name]
    assert run["dataset_fingerprint"] == room.fingerprint()
    assert run["metrics"]["eligible"] == eligible
    rows.append([run["request"]["options"]["bridge_weight"], run["evening_rank"] or "Outside top four",
                 ", ".join(run["order"]), round(run["metrics"]["mean_relevance"], 3),
                 run["metrics"]["selected"]["repeated"]])
show_table(["Approval weight", "Evening rank", "Ranked IDs", "Relevance", "Extra copies"], rows)"""),
        markdown(r"""At .15 the trial is still third. At .20 a third version of the register story makes the feed and the trial disappears. The relevance proxy rises. What might a reader interested in late access lose?

### Who is missing a rating?

Hide quality for the entire morning position or hostility for one publisher. Compare the missing share of all eligible posts with the missing share in the four selections. Then try two deliberately questionable ratings while keeping every word of each post fixed. These changes test reliance on supplied inputs. They have no independent validation."""),
        code("""rows = []
for name in ("no_quality", "no_view", "no_morning_quality", "no_hostility", "no_river_hostility",
             "inflate_rumor", "penalize_anger"):
    run = cases[name]
    edits = run["label_changes"]
    field = edits[0]["field"]
    pool, feed = (run["metrics"][key] for key in ("eligible", "selected"))
    rows.append([name, field, ", ".join(e["id"] for e in edits),
                 f'{pool["missing"][field]}/{pool["count"]}', f'{feed["missing"][field]}/{feed["count"]}',
                 ", ".join(run["order"])])
show_table(["Run", "Field", "Edited IDs", "Missing in pool", "Missing in feed", "Ranked IDs"], rows)
print("One exact edit", cases["penalize_anger"]["label_changes"])
print("Original fingerprint", cases["penalize_anger"]["reference_fingerprint"])
print("Changed fingerprint", cases["penalize_anger"]["dataset_fingerprint"])"""),
        markdown(r"""Hiding quality for five of ten eligible posts leaves only one missing label in the selected four. The weak closure argument enters at rank four. Hiding the evening trial's perspective also reduces the number of known positions. Compare the two runs that mask hostility. One hides four ratings and the other hides one, yet both produce the same order.

### How can a feed cover every position and offer no alternative?

Remove every eligible position except the morning proposals. Retain the unrelated orchard post. Then change only the exact-source cap. The smaller corpus has its own TF-IDF vocabulary, so compare cap effects within that corpus."""),
        code("""print("Removed from corpus", cases["narrow_default"]["removed_ids"])
assert cases["narrow"]["reference_fingerprint"] == cases["narrow"]["dataset_fingerprint"]
for name in ("narrow_default", "narrow"):
    run = cases[name]
    m = run["metrics"]
    print("Cap", run["request"]["options"]["source_cap"], "•", run["order"])
    print(m["candidate_count"], "eligible,", m["count"], "selected,", m["shortfall"], "unfilled")
    print("Covered", m["unique_perspectives"], "of", m["available_perspectives"], "positions")"""),
        markdown(r"""Even with a vacancy the unrelated post stays out. All three selected posts under the strict cap carry the same text under different names.

## 5. Inspect words separately from ranking

The payroll criticism is angry. The memo asks politely before dehumanizing people. The staffing request ties disagreement to loyalty despite a zero hostility label. The table separates supplied labels from offline observations. External facts remain unassessed."""),
        code("""from commonlens.inspection import inspect_item, validate_assessment
from commonlens.models import item_text

for key in ("anger", "memo", "loyalty"):
    post = by_id[key]
    report = inspect_item(post)
    print(key, "• supplied hostility", post.hostility, "•", post.body)
    print(report["status"], "•", [f["explanation"] for f in report["findings"]])
print(report["scope"])
assert compare(room, k=4, options=Options(exploration=0.90)) == experiment"""),
        markdown(r"""### Inspect a claim across an emoji and a paragraph break

Offsets count Unicode code points in the supplied title, two newline characters, then the body. The start is included and the end excluded. Verify the exact quote. “Supported” refers to this interpretation of the text. The pump's future performance remains an open question.

Compare direct wording with an attributed quotation, a fragment, and a report whose analysis completed without a finding."""),
        code("""texts = load_dataset(examples / "reasoning.json")
passages = {x.id: x for x in texts.items}
pump = passages["support"]
report = inspect_item(pump)
finding = report["findings"][0]
span = finding["spans"][0]
print(item_text(pump))
print(span, finding["status"], "• external verification", report["verification"])
assert item_text(pump)[span["start"]:span["end"]] == span["quote"]
for key in ("only", "counterspeech", "choice-fragment", "safety"):
    result = inspect_item(passages[key])
    print(key, result["status"], [f["status"] for f in result["findings"]], result["limitations"][0])"""),
        markdown(r"""## 6. Find a miss

Read both notices. What must a singer do to keep a seat? Which sentence determines whether signing up is voluntary? The wording “If you sign, we will keep your seat” occurs in both notices."""),
        code("""for key in ("roll", "signup"):
    notice = passages[key]
    print(item_text(notice))
    print("Offline findings", inspect_item(notice)["findings"])"""),
        markdown(
            r"""One condition reaches across paragraphs. The literal scanner misses it. Import the supplied **authored** interpretation to inspect both spans together. This separate file illustrates how a tentative reading can be preserved and disputed. It does not count as an offline detection or a model result."""
        ),
        code("""import json
from dataclasses import replace

notice = passages["roll"]
sidecar = json.loads((examples / "roll.assessment.json").read_text(encoding="utf-8"))
authored = validate_assessment(notice, sidecar)
finding = authored["findings"][0]
print(authored["provenance"])
print(finding["status"], "•", finding["explanation"])
for span in finding["spans"]:
    print(span["start"], span["end"], "•", span["quote"])
print(finding["limitations"])

reviewed = json.loads(json.dumps(authored))
reviewed["findings"][0].update(review="disputed", note="Could there be another way to renew?")
validate_assessment(notice, reviewed)
assert authored["findings"][0]["review"] == "unreviewed"
try:
    validate_assessment(replace(notice, body=notice.body + " Appeals are possible."), reviewed)
except ValueError as exc:
    print("Changed text rejected", exc)
else:
    raise AssertionError("The old finding should be stale")"""),
        markdown(r"""## 7. Check the denominator

These are authored development examples in English. Abstentions include ambiguous quotations and negations. A benign example can receive no finding because the scanner abstained. Count that separately from completed scans.

A valid span establishes a text match. It cannot establish a correct interpretation. Live model quality and independent reader judgments remain unevaluated."""),
        code("""from scripts.evaluate_scenarios import inspection_scenarios

evaluation = inspection_scenarios(texts)
show_table(["Development check", "Count", "Denominator"],
           [[key, *counts] for key, counts in evaluation["counts"].items()])
print("Missed examples", evaluation["missed"])"""),
        markdown(r"""## 8. Compare two scanner versions on the same passages

Keep the original regression examples above separate from this new collection. Both the new passages and their expectations are machine-authored. Families keep related paraphrases and counterexamples together. Development examples informed the scanner. The reserved set allows a separate look at other families, without supplying independent human judgments.

The evaluator checks the corpus and manifest fingerprints against the frozen v0.2 results, validates the original evidence and runs today's scanner on the same wording. The default path works offline. Read each count against its own denominator. Flagged benign cases, completed empty scans and abstentions answer different questions."""),
        code("""from scripts.inspection_evaluation import evaluate

comparison = evaluate(examples)
before, after = comparison["baseline"], comparison["offline"]
print("Corpus fingerprint", comparison["dataset_fingerprint"])
print("Manifest fingerprint", comparison["manifest_fingerprint"])
print("Outside the counts", after["excluded"])

def fraction(counts):
    n, total = counts
    return f"{n}/{total}" if total else "—"

rows = []
for split in ("development", "reserved"):
    old, new = (run["by_split"][split]["counts"] for run in (before, after))
    for metric in ("positive_category_detected", "benign_flagged", "benign_clear", "benign_abstentions",
                   "all_abstentions", "failed", "partial", "valid_spans"):
        rows.append([split, metric, fraction(old[metric]), fraction(new[metric])])
show_table(["Family split", "Check", "v0.2", "Current"], rows)"""),
        markdown(r"""### Examine two changed decisions and two remaining misses

Both versions miss all six expected categories on the reserved cases. We looked at these families after freezing the scanner. They are now exposed. A future test of generalization needs fresh families.

Read the entire passage before looking at the reference rationale. Which speaker owns each assertion? Does a nearby negation concern this assertion or another subject? A matched category and an exact quote still leave room for a mistaken interpretation."""),
        code("""collection = load_dataset(examples / "inspection_cases.json")
references = {case["id"]: case for case in comparison["manifest"]["cases"]}
print("Changed status or findings", comparison["changed"])
print("Missed category", after["missed"])
print("Flagged benign cases", after["flagged"])

for key in ("note-13", "note-22", "note-26", "note-42"):
    ref = references[key]
    print(key, "•", ref["family"], "•", ref["split"])
    print(item_text(collection.item(key)))
    print("Reference", ref["expectation"], ref["category"], "•", ref["rationale"])
    for result in (before, after):
        report = result["assessments"][key]
        print(report["version"], report["status"], "•", report["limitations"][0])
        for finding in report["findings"]:
            print(finding["status"], finding["explanation"], [s["quote"] for s in finding["spans"]])
            print(finding["limitations"][0])"""),
        markdown(r"""In `note-13`, the treasurer's absence is in a separate paragraph. The current scanner makes a tentative observation about disagreement. In `note-22`, the writer attributes the accusation to a contractor and objects. The earlier flag becomes an abstention. That removes one false flag without adding a completed benign decision. In `note-26`, the negation concerns the rain, but it shares a paragraph with the attack. Both versions abstain.

In the reserved case `note-42`, the condition on a ride appears in a different paragraph from the offer. Both versions finish with no findings. Compare that outcome with the abstention on `note-26`. What would a reader need to see to understand the difference?

### What further evidence would help?

Ask independent readers to mark who is speaking, quote relevant wording and explain alternative readings without seeing scanner output. Keep disagreement visible. The evaluation script can import those judgments separately. A new label on a synthetic file cannot establish independence.

With permission to send the passages, a bounded provider run could test whether a contextual model catches indirect links without flagging more benign examples. Review the destination, model, fields and request count first. Compare the same cases and examine refusals and invalid output alongside findings. This notebook makes no such requests. Reader understanding and longer-term effects need a separate study."""),
        markdown(r"""## 9. Reopen a reading session

In the browser, choose **New collection** and **Add passage** to start from scratch, or import a collection in feed settings. Choose a source, publication date and topic that you can document. **Check explicit patterns** runs locally. **Save session** downloads the passages, current controls, assessments and private notes together. **Open session** validates the file and recalculates the feeds. Keep the file private.

Here we use a collection of complete fictional workshop letters. Save one disputed finding in memory. Compare the order with the same settings and no assessment. No provider credentials, permission to send text, rankings or browser usefulness ratings belong in the file."""),
        code("""from commonlens import __version__
from commonlens.session import FORMAT, decode_session, session_request

letters = load_dataset(examples / "reading_cases.json")
post = letters.item("queue-a")
reading = inspect_item(post)
reading["findings"][0].update(review="disputed", note="Check who is speaking before attributing the insult.")
settings = {"profile_id": letters.profiles[0].id, "query": "gallery visitors", "k": 4,
            "topics": [post.topic], "options": Options().__dict__,
            "displayed": {"left": "baseline", "right": "relevance"}}
session = {"format": FORMAT, "schema_version": 1, "version": __version__,
           "dataset": letters.to_dict(), "settings": settings, "assessments": {post.id: reading}}
wire = json.dumps(session, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
restored = session_request(decode_session(wire))
assert restored["session"] == session
assert restored["comparison"] == session_request({**session, "assessments": {}})["comparison"]
print(len(wire), "bytes, restored note", restored["session"]["assessments"][post.id]["findings"][0]["note"])
print("Relevance order", [row["id"] for row in restored["comparison"]["runs"]["relevance"]["items"]])"""),
        markdown(r"""## 10. Separate literal matches from questions about context

The new **Workshop letters** passages and reference expectations are machine-authored and unreviewed. A mechanism describes the pattern being tested. A family keeps a passage and its contrasting version together. The release uses the unchanged v0.3 scanner. Its four mechanisms were known when writing the examples. All families are now exposed.

Evaluate this supplied corpus with its own manifest. Request the saved v0.2 assessments explicitly. The **contextual** group names a question about broader relationships. Both columns here come from offline scanners."""),
        code("""inputs = dict(corpus=examples / "reading_cases.json", manifest=examples / "reading_manifest.json",
              reviews=examples / "reading_reviews.json")
workshop = evaluate(examples, **inputs, saved=examples / "reading_v02.json")
assert len(workshop["paired_reference"]["ids"]) == len(letters.items)
rows = []
for group in ("explicit", "contextual"):
    for label, method in (("v0.2", "saved"), ("Current", "offline")):
        counts = workshop[method]["by_group"][group]["counts"]
        fields = ("positive_category_detected", "benign_flagged", "benign_clear", "benign_abstentions")
        rows.append([group, label, *[fraction(counts[field]) for field in fields]])
show_table(["Group", "Scanner", "Matched", "Benign flags", "Benign clear", "Benign abstentions"], rows)
for key in ("fund-b", "grant-a", "grant-b"):
    print(key, item_text(letters.item(key)))
    print("Current scan", workshop["offline"]["assessments"][key]["status"])"""),
        markdown(r"""Read the second paragraph of `fund-b`. Who made the accusation? An abstention leaves that question open. All four reserved benign counterparts in the explicit group received abstentions. In `grant-a` and `grant-b`, compare the receipt rules, evidence and stated reasons for requiring another document. Both scans finish empty. The literal patterns miss the unequal standard in the first letter.

A model assessment would require a separate, authorized run. No live model quality or effect on readers has been measured.

## 11. Keep conflicting readings visible

The nine judgments below are **fabricated for testing**. Neither pseudonym represents a participant. Each reading concerns one question on one exact text. Count the six distinct texts separately. Inspect how a treatment finding on `queue-a` can coexist with a benign judgment about support. A reviewer's uncertainty and a scanner's abstention have different meanings."""),
        code("""reviews = workshop["review_comparison"]
run = reviews["runs"]["offline"]
print(workshop["reviews"]["source"])
print(reviews["judgments"], "judgments on", reviews["unique_texts"], "texts")
print(len(reviews["unreviewed_ids"]), "items without judgments")
for difference in reviews["disagreements"]:
    print(difference["id"], difference["category"], difference["expectations"])
show_table(["Reader", "Question", "Expectation", "Matching finding IDs", "Wholly empty"],
           [[row["reviewer"], row["category"], row["expectation"],
             ", ".join(row["matching_findings"]) or "—", str(row["completed_empty"])]
            for row in run["cases"] if row["id"] == post.id])
for judgment in workshop["reviews"]["judgments"]:
    if judgment["id"] == post.id:
        print(judgment["reviewer"], judgment["category"], judgment["rationale"])"""),
        markdown(r"""### Replay only the assessment that was actually saved

Write our synthetic session to a temporary file and evaluate it without requesting inference. Use the intersection of attempted IDs for comparisons. The other letters have no saved decision. Their missing assessments cannot count as benign outcomes."""),
        code("""from tempfile import TemporaryDirectory

with TemporaryDirectory() as directory:
    path = Path(directory) / "session.json"
    path.write_bytes(wire)
    replay = evaluate(examples, **inputs, saved=path)
paired = replay["review_comparison"]["paired"]
assert paired["ids"] == [post.id]
print("Reviewed items with both attempts", paired["ids"])
print("Reviewed items without both attempts", paired["unmatched_ids"])
print("Unassessed letters in the saved session", len(replay["saved"]["excluded"]))
print("The explanation and evidence are available for inspection")
print(replay["saved"]["assessments"][post.id]["findings"][0]["explanation"])
print(replay["saved"]["assessments"][post.id]["findings"][0]["spans"])"""),
        markdown(r"""## 12. What did the scanner return on published writing?

The [sampling record](../docs/sampling.md) documents four kinds of English text on GOV.UK. Count publishing organisations separately from documents. All belong to one government source family. Each document contributes two passages. Its title is repeated, so the passages are related.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/). No human reference answers accompany the [passages](../examples/public_reading.json)."""),
        code("""from scripts.verify_public import verify

verify(examples)
public = load_dataset(examples / "public_reading.json")
archive = examples / "results" / "public_offline.json"
study = json.loads(archive.read_text(encoding="utf-8"))["evaluation"]
sample = study["composition"]
print({key: sample[key] for key in ("passages", "unique_texts", "documents", "sources", "contexts")})
print(sample["context_counts"])
print("Source families", sorted({item.source_family for item in public.items}))
for key in ("filing-b", "nhs-b"):
    entry = public.item(key)
    print(entry.id, entry.source, entry.url)
    print(item_text(entry))"""),
        markdown(r"""### Compare the original run with an offline replay

Does a filing deadline tell a reader what they may question? Who or what is the target of criticism in the speech? Look for the exact relationship, keeping policy restrictions, disagreement and personal attacks distinct. The scanner only checks a few explicit patterns. An empty completed scan leaves these questions open."""),
        code("""repeat = evaluate(examples, corpus=examples / "public_reading.json",
                  manifest=examples / "public_manifest.json", saved=archive,
                  saved_run="offline", max_requests=len(public.items))
original = study["offline"]
assert repeat["saved"]["run_id"] == original["run_id"]
assert repeat["saved"]["assessments"] == original["assessments"]
assert repeat["offline"]["counts"] == original["counts"]
print("Saved run", original["run_id"], original["started_utc"])
for key, (n, total) in original["counts"].items():
    print(key, f"{n}/{total}" if total else "unavailable")
print("Passages with a finding by question", original["by_category"])
print("Human coverage", study["review_coverage"])
assert "contextual" not in study and "reviews" not in study
assert all(study[field] is None for field in ("review_comparison", "reference_metrics", "finding_quality"))
print("Live comparison, human category matches and explanation quality are unavailable.")"""),
        markdown(r"""The [saved report](../examples/results/public_offline.json) records a proposed batch separately from observations. The request count in that plan measures no actual calls. There are no explanations to judge from this run. To investigate possible misses, use the [first-reading packets](../docs/review.md) without showing readers these results. Keep the [study handoff](../docs/public_reading.md) with the exact inputs.

## Try another comparison

1. Keep the candidate filters fixed and compare two smaller exploration changes. Which changed placements survive?
2. Read `digest` beside `register`. Would you keep those perspective labels? Document and rerun one alternative taxonomy.
3. Write a paired paraphrase of the choir notices. Keep related templates together in any future held-out split.

Reproduce the historical scenarios with `python scripts/evaluate_scenarios.py --output outputs/scenarios.json` using a new file. See `docs/evaluation.md` for the Workshop letters command and the live preview. The export records the settings, orders, fingerprints and assessments. No randomness is used. Read `docs/coverage.md` for the measured limits and `docs/research_protocol.md` for how to study reader understanding separately."""),
    ],
)
print("Created four Jupyter walkthroughs.")
