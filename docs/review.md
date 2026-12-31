# Two private readings

Human review is pending. The two packet codes reserve places for people. Neither code
represents a respondent. No one has supplied a judgment about a passage or a finding.

The owner should arrange two independent readings of each passage if possible. Keep
each person's files separate. Explain what will be retained and obtain permission
before collecting or sharing any response. Store the code key separately. Keep
packets, returns, frozen files and reports containing judgments private. All commands
below run locally from the repository root. Use fresh destinations. The tools refuse
to overwrite earlier files.

## 1. Give each person just their own first packet

```sh
python scripts/review_packets.py first --corpus examples/public_reading.json \
  --reviewers R01 R02 --out-dir outputs/review-v05/first
```

Give R01 only `R01.html` and `R01.csv`, and likewise for R02. Keep system output,
the evaluation report and other responses out of sight. Each HTML file contains
the reading rubric, exact titles and bodies and an attribution appendix. Passage
numbers follow corpus order. The HTML runs without scripts or network access.

Ask each reader to open the HTML locally, import the UTF-8 CSV with every column set
to plain text and return only their completed CSV. Treat returned files as untrusted
text, including any spreadsheet formulas. Save a private copy of the original answer
file for the reader to consult in the second round.

- Keep all rows and prefilled values. Enter a review date as `YYYY-MM-DD`, describe
  how you worked, your relationship to the project and prior familiarity with the
  rubric. Declare exposure to system output or others' answers as `none`,
  `unblinded` or `unsure`. Describe any exposure or uncertainty in `exposure_details`.
- Read only the supplied title and passage. Answer `support`, `choice` and
  `treatment` separately. Use `positive` for a specific concerning relationship
  in the text. This says nothing about intent, factual falsehood, ideology or
  character. Use `benign` only for the question considered, `uncertain` for
  ambiguity or insufficient context, and `out_of_scope` when the question falls
  outside what you can assess.
- Explain each answer. Copy up to three exact, contiguous quotes where relevant,
  one per quote cell. A positive needs at least one. If you consulted anything
  else, describe it in `external_context` on each affected row. Leave every
  answer cell blank on skipped rows. Preserve the prefilled codes.

## 2. Close and freeze the first round before revealing any findings

Save genuine returned files under `outputs/review-v05/returned-first/`. List only
people who answered at least one question. A partly answered packet is valid.
With no returns, skip this step and the later commands that require a frozen file.

```sh
python scripts/review_packets.py freeze --corpus examples/public_reading.json \
  --responses outputs/review-v05/returned-first/R01.csv outputs/review-v05/returned-first/R02.csv \
  --output outputs/review-v05/frozen.json
python scripts/evaluate_scenarios.py --corpus examples/public_reading.json \
  --manifest examples/public_manifest.json --reviews outputs/review-v05/frozen.json \
  --saved examples/results/public_offline.json --saved-run offline \
  --output outputs/review-v05/compared.json
```

Archive the frozen JSON and returned originals unchanged. The digest detects edits.
It cannot authenticate a reader, establish that submissions were independent or
prevent an operator from replacing files. Do not backfill skipped responses after
the reveal. Disclose self-review, convenience sampling, relationships and actual
coverage when reporting results. A single returned packet is still useful.

In the comparison report, inspect `evaluation.reviews` for individual declarations,
rationales and quotes. Rows with outside context or possible exposure stay in
`separate_judgments`. Only reportedly blinded, passage-only rows enter
`review_comparison`. Inspect disagreement and coverage by reviewer and question.
The saved and newly computed offline runs check reproducibility of the same
method. Category matches alone cannot establish whether explanations are fair.
For an authorized contextual run, repeat the comparison using
`--saved outputs/public-live.json --saved-run contextual` and a fresh output path.

## 3. Review the exact findings separately

Choose the **original** report. If an authorized live evaluation exists, use
`outputs/public-live.json` to include both methods. A replay creates a new run ID.
Use the same original file and seed through the rest of this round.

```sh
report=examples/results/public_offline.json
python scripts/review_packets.py quality --corpus examples/public_reading.json \
  --report "$report" --output outputs/review-v05/quality-pending.json
```

This command needs no responses. With zero findings there is no quality estimate
and no second reading to solicit. The packet command below then emits a notice in
each HTML file and no CSV. When findings exist and the first round is frozen, run

```sh
python scripts/review_packets.py second --corpus examples/public_reading.json \
  --frozen outputs/review-v05/frozen.json --report "$report" --seed 42 \
  --out-dir outputs/review-v05/second
```

Give each person only their own second HTML and CSV. They may refer to their own
original responses. Order is shuffled per pseudonym using the seed. Method and
model labels, fixed scanner scope notes and adapter validation counters are
withheld. Explanations, quotes and finding limitations remain verbatim. Wording
can still suggest the source. In this round declare exposure to method identities or other readers'
judgments. Record any outside context again.

For each finding, compare the exact explanation with the quoted evidence and
passage. Enter `supported`, `partly_supported`, `unsupported` or `uncertain` in
`support`. Explain your reasoning, including attribution errors, omissions,
unjustified accusations or inadequate uncertainty where relevant. In `addresses`,
identify an earlier positive question on that passage only if the explanation
actually addresses your concern. A shared category alone is insufficient.
Use `no` if it missed your concern, `uncertain` if unsure, `no_concern` if your
prior answers contained no positives, or `not_reviewed` if you skipped the passage.

Save actual second returns under `outputs/review-v05/returned-second/`. Again,
list only respondents.

```sh
python scripts/review_packets.py quality --corpus examples/public_reading.json \
  --frozen outputs/review-v05/frozen.json --report "$report" --seed 42 \
  --responses outputs/review-v05/returned-second/R01.csv outputs/review-v05/returned-second/R02.csv \
  --output outputs/review-v05/quality.json
```

The importer checks the corpus, rubric, first-round digest, seed, run IDs,
assessment and exact finding content including spans. A changed quote or
explanation invalidates the packet even when the passage stayed the same.
Use each judgment's `reference` to locate the run, item and finding in the
original report. Preserve disagreements and any later adjudication separately.

Read each run's `support_counts` as pairs of label count and eligible judgment rows.
A null value means unavailable. Check `unreviewed`, distinct passages, findings,
reviewers and judgment rows separately. Repeated readings of one finding do not
increase the number of independent passages. Exposed responses and responses
using external context remain separate, including second readings linked to
outside context on that passage in the first round.
