"use strict";

const $ = (id) => document.getElementById(id);
const labels = {
  ai_work: "AI & work",
  urban_mobility: "Urban mobility",
  housing: "Housing",
  energy: "Energy",
  digital_privacy: "Digital privacy",
};
const pretty = (s) =>
  Object.hasOwn(labels, s)
    ? labels[s]
    : s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
const fmt = (n, places = 2) => (n == null ? "—" : Number(n).toFixed(places));
const pct = (n) => (n == null ? "—" : Math.round(n * 100) + "%");
const coverage = (n, available) => (available ? `${n} / ${available}` : "—");
const optionKeys = [
  "exploration",
  "evidence_weight",
  "hostility_penalty",
  "bridge_weight",
  "relevance_floor",
];
const state = {
  version: null,
  dataset: null,
  original: null,
  custom: false,
  policies: {},
  defaults: {},
  result: null,
  sequence: 0,
  feedback: [],
};
let controller, inspector, toastTimer, datasetImport, saving, savedWork;
const feedbackKey = "commonlens.feedback.v1";
const sessionLimit = 5_000_000;

function node(tag, className, text) {
  const item = document.createElement(tag);
  if (className) item.className = className;
  if (text !== undefined) item.textContent = String(text);
  return item;
}
function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    $("toast").hidden = true;
  }, 4000);
}
function showError(error) {
  $("error").textContent = error.message || String(error);
  $("error").hidden = false;
}
function resetError() {
  $("error").hidden = true;
}
async function api(path, body, signal) {
  const response = await fetch(
    path,
    body === undefined
      ? { signal }
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: typeof body === "string" ? body : JSON.stringify(body),
          signal,
        },
  );
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("The local server returned an unreadable response.");
  }
  if (!response.ok)
    throw new Error(data.error || `Request failed (${response.status})`);
  return data;
}
function settings() {
  const options = {};
  optionKeys.forEach((key) => (options[key] = Number($(key).value)));
  options.source_cap = Number($("source_cap").value);
  options.min_ratings = state.defaults.min_ratings;
  return options;
}
function controls() {
  const topics = [...document.querySelectorAll("#topics input:checked")].map(
    (input) => input.value,
  );
  return {
    profile_id: $("profile").value,
    k: Number($("feed-size").value),
    query: $("query").value,
    topics,
    options: settings(),
  };
}
function request() {
  const result = controls();
  if (!result.topics.length)
    throw new Error("Choose at least one topic before running the comparison.");
  if (state.custom) result.dataset = state.dataset;
  return result;
}
function clearResults() {
  state.result = null;
  for (const id of [
    "left-feed",
    "right-feed",
    "tradeoffs",
    "changes",
    "comparison-summary",
    "comparison-settings",
    "warnings",
    "metric-table",
    "hhi-chart",
    "relevance-chart",
  ])
    $(id).replaceChildren();
  $("comparison-detail").hidden = true;
  $("comparison-detail").open = false;
  $("export-results").disabled = $("export-benchmark").disabled = true;
}
function useDataset(dataset, custom, assessments = {}, reading = null) {
  ++state.sequence;
  controller?.abort();
  saving?.abort();
  inspector.reset(assessments);
  resetError();
  $("toast").hidden = true;
  $("passage-status").hidden = true;
  clearResults();
  resetSweep();
  state.dataset = dataset;
  state.custom = custom;
  $("run").textContent = "Refresh comparison ↗";
  $("reset-data").hidden = !custom;
  $("empty-collection").hidden = !!dataset;
  $("reading-comparison").hidden = !dataset;
  for (const id of [
    "profile",
    "query",
    "run",
    "reset-settings",
    "download-data",
    "save-session",
    "run-sweep",
    "feed-size",
    "source_cap",
    ...optionKeys,
  ])
    $(id).disabled = !dataset;
  fillDataset();
  if (reading) restoreControls(reading);
  savedWork = dataset ? workSnapshot() : null;
}
function fillDataset() {
  $("profile").replaceChildren();
  $("topics").replaceChildren();
  if (!state.dataset) {
    $("dataset-title").textContent = "New collection";
    $("dataset-meta").textContent = "Add a passage to choose interests.";
    $("data-notice").textContent = "";
    $("query").value = "";
    return;
  }
  state.dataset.profiles.forEach((p) => {
    const opt = node("option", "", p.label);
    opt.value = p.id;
    $("profile").append(opt);
  });
  $("query").value = state.dataset.profiles[0].query;
  [...new Set(state.dataset.items.map((x) => x.topic))]
    .sort()
    .forEach((topic, i) => {
      const label = node("label");
      const input = node("input");
      input.type = "checkbox";
      input.value = topic;
      input.checked = true;
      input.id = `topic-${i}`;
      label.append(input, document.createTextNode(pretty(topic)));
      $("topics").append(label);
      input.addEventListener("change", run);
    });
  $("dataset-title").textContent = state.dataset.dataset.title;
  const posts = state.dataset.items.length;
  const topics = $("topics").childElementCount;
  $("dataset-meta").textContent =
    `${posts} ${posts === 1 ? "post" : "posts"} · ${topics} ${topics === 1 ? "topic" : "topics"} · ${state.dataset.dataset.kind}`;
  $("data-notice").textContent =
    state.dataset.dataset.kind === "synthetic"
      ? "Synthetic sandbox: every post, source, score and audience rating is fictional. These results demonstrate behavior, not real-world effectiveness."
      : "Imported dataset: annotations and source claims are supplied inputs. Review provenance and missing labels before interpreting the results.";
}
function resetControls(keepFilters = false) {
  optionKeys.forEach((key) => {
    if (keepFilters && key === "relevance_floor") return;
    $(key).value = state.defaults[key];
    $(`${key}-value`).textContent = pct(state.defaults[key]);
  });
  $("source_cap").value = state.defaults.source_cap;
  if (!keepFilters) $("feed-size").value = "12";
}
function resetSweep() {
  $("sweep-output").replaceChildren(
    node(
      "p",
      "empty-note",
      "Run a sweep to inspect the relevance–diversity trade-off.",
    ),
  );
}
function present(result) {
  state.result = result;
  render();
  $("export-results").disabled = $("export-benchmark").disabled = false;
}
async function run(addedId) {
  const sequence = ++state.sequence;
  controller?.abort();
  controller = new AbortController();
  resetError();
  $("run").disabled = true;
  $("run").textContent = "Comparing…";
  resetSweep();
  $("passage-status").hidden = typeof addedId !== "string";
  try {
    const body = request();
    if (typeof addedId === "string") body.added_id = addedId;
    const { added_eligible: eligible, ...result } = await api(
      "/api/compare",
      body,
      controller.signal,
    );
    if (sequence !== state.sequence) return;
    present(result);
    return { eligible };
  } catch (error) {
    if (error.name !== "AbortError" && sequence === state.sequence) {
      clearResults();
      showError(error);
    }
  } finally {
    if (sequence === state.sequence) {
      $("run").disabled = false;
      $("run").textContent = "Refresh comparison ↗";
    }
  }
}
function rankingDescription(policy) {
  const o =
    policy === "baseline"
      ? state.result.baseline.options
      : state.result.request.options;
  if (policy === "commonlens" || policy === "baseline")
    return `exploration ${pct(o.exploration)}, evidence ${pct(o.evidence_weight)}, hostility penalty ${pct(o.hostility_penalty)}, panel approval ${pct(o.bridge_weight)} (minimum ${o.min_ratings} ratings per panel), source cap ${o.source_cap || "off"}`;
  if (policy === "diversity")
    return `exploration ${pct(o.exploration)} for lexical novelty`;
  if (policy === "chronological") return "newest first";
  if (policy === "engagement") return "highest supplied engagement first";
  return "highest relevance first";
}

function explainFeed(data, policy) {
  const m = data.metrics;
  const { eligible, selected } = m;
  const req = state.result.request;
  const profile = state.dataset.profiles.find((p) => p.id === req.profile_id);
  const detail = node("details", "why-feed");
  const line = (text) => detail.append(node("p", "", text));
  detail.append(node("summary", "", "Why this feed?"));
  line(`${data.label} · ${rankingDescription(policy)}.`);
  line(
    `${eligible.count} of ${state.dataset.items.length} posts were eligible. ${profile.label} · ${req.topics.map(pretty).join(", ")} · query ${req.effective_query ? "“" + req.effective_query + "”" : "empty"} · minimum relevance ${pct(req.options.relevance_floor)}.`,
  );
  line(
    `${selected.count} of ${req.k} requested posts selected. Mean relevance combines topic interest (65%) and query similarity (35%).`,
  );
  if (m.shortfall)
    line(
      `Short by ${m.shortfall}. ${eligible.count < req.k ? "Too few eligible posts. " : ""}${selected.count < eligible.count ? "The exact-source cap limits selection." : ""}`,
    );
  if (!eligible.count) return detail;

  const top = (group) => {
    const first = Object.entries(group.sources).sort((a, b) => b[1] - a[1])[0];
    return first ? `${first[0]} (${first[1]}/${group.count})` : "none";
  };
  line(
    `Largest source among eligible posts · ${top(eligible)}. In this feed · ${top(selected)}.`,
  );
  const pairs = (selected.count * (selected.count - 1)) / 2;
  line(
    pairs
      ? `Mean text distance ${fmt(m.text_diversity)} across ${pairs} selected pairs. Different wording can express the same position.`
      : "Text distance needs at least two posts.",
  );
  line(
    `Extra copies · ${eligible.repeated}/${eligible.count} eligible and ${selected.repeated}/${selected.count} selected. We match bodies (or titles for empty bodies) ignoring case and whitespace differences.`,
  );
  const missing = Object.entries(eligible.missing)
    .filter(([, n]) => n)
    .map(
      ([key, n]) =>
        `${key === "ratings" ? "All panel ratings" : pretty(key)} ${selected.missing[key]} / ${n}`,
    );
  line(
    missing.length
      ? `Posts missing labels (selected / eligible) · ${missing.join(" · ")}.`
      : "All eligible posts include evidence, hostility, perspective and family labels and some panel ratings.",
  );

  const breakdown = node("details", "breakdown");
  breakdown.append(
    node("summary", "", "Perspectives, source families and repeated text"),
  );
  breakdown.append(
    node(
      "p",
      "",
      `Counts show selected / eligible posts. Each perspective belongs to a specific topic. Families are supplied labels and do not change ranking or establish ownership.`,
    ),
  );
  const counts = node("ul");
  counts.tabIndex = 0;
  for (const topic of req.topics) {
    const positions = eligible.perspectives.filter((p) => p.topic === topic);
    if (positions.length < 2)
      counts.append(
        node(
          "li",
          "",
          `${pretty(topic)} · No labeled alternative in the eligible pool.`,
        ),
      );
    for (const pos of positions) {
      const n =
        selected.perspectives.find(
          (p) => p.topic === topic && p.viewpoint === pos.viewpoint,
        )?.count ?? 0;
      counts.append(
        node(
          "li",
          "",
          `${pretty(topic)} · ${pretty(pos.viewpoint)} · ${n}/${pos.count}`,
        ),
      );
    }
  }
  for (const [name, n] of Object.entries(eligible.families)) {
    const found = Object.hasOwn(selected.families, name)
      ? selected.families[name]
      : 0;
    counts.append(node("li", "", `Family · ${name} · ${found}/${n}`));
  }
  if (eligible.duplicates.length) {
    const posts = new Map(state.dataset.items.map((post) => [post.id, post]));
    const picked = new Set(data.items.map((post) => post.id));
    for (const group of eligible.duplicates) {
      const sources = group.map(
        (id) =>
          `${id} (${posts.get(id).source}${picked.has(id) ? ", selected" : ""})`,
      );
      counts.append(node("li", "", "Repeated text · " + sources.join(", ")));
    }
  }
  breakdown.append(counts);
  detail.append(breakdown);
  return detail;
}

function compareToDefaults(policy, run) {
  const base = state.result.baseline;
  const posts = new Map(
    [...base.items, ...run.items].map((x) => [x.id, x.title]),
  );
  $("comparison-detail").hidden = false;
  $("comparison-settings").textContent =
    `Compare the second feed (${run.label}) to default CommonLens with the same ${run.metrics.candidate_count} eligible posts, interests and filters. Defaults · ${rankingDescription("baseline")}. Second feed · ${rankingDescription(policy)}.`;
  $("tradeoffs").replaceChildren(
    table(
      [
        "Ranking",
        "Posts",
        "Shortfall",
        "Mean relevance",
        "Sources",
        "Perspectives",
        "Text distance",
        "Extra copies",
        "Mean hostility (rated)",
      ],
      [base, run].map(({ label, metrics: m }) => [
        label,
        m.count,
        m.shortfall,
        fmt(m.mean_relevance),
        coverage(m.unique_sources, m.available_sources),
        coverage(m.unique_perspectives, m.available_perspectives),
        fmt(m.text_diversity),
        m.selected.repeated,
        `${fmt(m.mean_hostility)} (${coverage(m.count - m.selected.missing.hostility, m.count)})`,
      ]),
    ),
  );
  $("change-count").textContent =
    `Sources and topic perspectives show selected / available. Text distance averages selected pairs. Hostility uses supplied ratings only. ${run.changes.length} of ${posts.size} distinct posts changed position, entered or left. Dashes mark missing measures or absent posts.`;
  $("changes").hidden = !run.changes.length;
  $("changes").replaceChildren(
    table(
      ["Default", "Second feed", "Post"],
      run.changes.map(({ id, before, after }) => [
        before ?? "—",
        after ?? "—",
        posts.get(id) + " · " + id,
      ]),
    ),
  );
}

function feedHeader(runData, policy) {
  const header = node(
    "div",
    `feed-header${policy === "commonlens" ? " highlight" : ""}`,
  );
  const top = node("div", "feed-headline");
  top.append(
    node("h2", "", runData.label),
    node(
      "span",
      "feed-tag",
      `${runData.metrics.count} / ${state.result.request.k} SELECTED`,
    ),
  );
  const metrics = node("div", "metric-strip");
  const m = runData.metrics;
  [
    [coverage(m.unique_sources, m.available_sources), "eligible sources"],
    [
      coverage(m.unique_perspectives, m.available_perspectives),
      "eligible perspectives",
    ],
    [pct(m.mean_relevance), "mean relevance"],
  ].forEach(([value, label]) => {
    const cell = node("div");
    cell.append(node("strong", "", value), node("span", "", label));
    metrics.append(cell);
  });
  header.append(top, metrics, explainFeed(runData, policy));
  return header;
}
function storageWarning(message) {
  $("storage-warning").textContent = message;
  $("storage-warning").hidden = !message;
  updateFeedback();
}
function getFeedback(itemId) {
  return state.feedback.find(
    (x) =>
      x.item_id === itemId &&
      x.dataset_fingerprint === state.result?.dataset_fingerprint,
  );
}
function saveRating(itemId, useful) {
  const fingerprint = state.result.dataset_fingerprint;
  state.feedback = state.feedback.filter(
    (x) => !(x.item_id === itemId && x.dataset_fingerprint === fingerprint),
  );
  state.feedback.push({
    item_id: itemId,
    dataset_fingerprint: fingerprint,
    useful,
    timestamp: new Date().toISOString(),
  });
  try {
    localStorage.setItem(feedbackKey, JSON.stringify(state.feedback));
    storageWarning("");
  } catch {
    storageWarning(
      "Browser storage is unavailable. Export ratings to keep this session's feedback.",
    );
  }
  document.querySelectorAll(".rating-button").forEach((button) => {
    const rating = getFeedback(button.dataset.itemId);
    button.setAttribute(
      "aria-pressed",
      String(
        Boolean(rating && rating.useful === (button.dataset.useful === "true")),
      ),
    );
  });
}
function post(item) {
  const card = node("article", "post");
  const top = node("div", "post-top");
  const time = node(
    "time",
    "",
    new Date(item.published_at).toLocaleDateString(undefined, {
      month: "short",
      day: "numeric",
      timeZone: "UTC",
    }),
  );
  time.dateTime = item.published_at;
  top.append(
    node("span", "rank", String(item.rank).padStart(2, "0")),
    node("span", "source", item.source),
    time,
  );
  const badges = node("div", "badges");
  badges.append(
    node("span", "badge", pretty(item.topic)),
    node("span", "badge position", pretty(item.viewpoint)),
  );
  const detail = node("details", "post-explanation");
  detail.append(node("summary", "", "Why this post?"));
  const reasons = node("ul", "explanations");
  item.explanations.forEach((text) => reasons.append(node("li", "", text)));
  const terms = node("dl", "component-list");
  Object.entries(item.components).forEach(([key, value]) =>
    terms.append(node("dt", "", pretty(key)), node("dd", "", fmt(value, 3))),
  );
  terms.append(
    node("dt", "", "Selection score"),
    node("dd", "", fmt(item.score, 3)),
  );
  const annotation = node(
    "p",
    "annotation-note",
    `Post ID ${item.id} · Supplied evidence ${fmt(item.quality)} · Hostility ${fmt(item.hostility)}. ${item.annotation_note || "No annotation provenance supplied."}`,
  );
  detail.append(
    reasons,
    terms,
    node(
      "p",
      "subtle",
      "These terms describe this selection step. To see changes in order, compare rankings.",
    ),
    annotation,
  );
  if (item.source_family)
    detail.append(
      node("p", "subtle", "Supplied source family · " + item.source_family),
    );
  if ("cross_audience" in item.components) {
    const ratings = Object.entries(item.ratings).map(
      ([name, r]) => `${name} ${fmt(r.mean)} (n=${r.count})`,
    );
    detail.append(
      node(
        "p",
        "subtle",
        ratings.length
          ? "Supplied panel means · " +
              ratings.join(" · ") +
              ". These do not estimate public opinion."
          : "No panel ratings supplied.",
      ),
    );
  }
  const feedback = node("div", "feedback-row");
  const inspect = node("button", "inspect-button", "Inspect reasoning");
  inspect.setAttribute("aria-haspopup", "dialog");
  inspect.setAttribute("aria-controls", "inspection");
  inspect.setAttribute("aria-label", `Inspect reasoning for ${item.title}`);
  inspect.addEventListener("click", () => inspector.open(item));
  feedback.append(inspect);
  const buttons = node("div", "feedback-buttons");
  [
    [true, "Useful"],
    [false, "Not useful"],
  ].forEach(([useful, text]) => {
    const button = node("button", "rating-button", text);
    button.type = "button";
    button.dataset.itemId = item.id;
    button.dataset.useful = String(useful);
    button.setAttribute("aria-label", `${text}: ${item.title}`);
    button.setAttribute(
      "aria-pressed",
      String(getFeedback(item.id)?.useful === useful),
    );
    button.addEventListener("click", () => saveRating(item.id, useful));
    buttons.append(button);
  });
  feedback.append(buttons);
  card.append(
    top,
    node("h3", "", item.title),
    node("p", "post-body", item.body),
    badges,
  );
  if (item.url) {
    const link = node("a", "post-link", "Open original source ↗");
    link.href = item.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    card.append(link);
  }
  card.append(detail, feedback);
  return card;
}
function renderFeed(containerId, policy) {
  const data =
    policy === "baseline" ? state.result.baseline : state.result.runs[policy];
  const container = $(containerId);
  const expanded = container.querySelector(".why-feed")?.open ?? false;
  const breakdown = container.querySelector(".breakdown")?.open ?? false;
  container.replaceChildren(feedHeader(data, policy));
  container.querySelector(".why-feed").open = expanded;
  if (breakdown && container.querySelector(".breakdown"))
    container.querySelector(".breakdown").open = true;
  data.items.forEach((item) => container.append(post(item)));
  if (!data.items.length)
    container.append(
      node(
        "p",
        "empty-feed",
        "No eligible posts. Lower minimum relevance or broaden the topic selection.",
      ),
    );
}
function table(headers, rows, emphasizeLast = false) {
  const result = node("table");
  const head = node("thead");
  const tr = node("tr");
  headers.forEach((text) => {
    const th = node("th", "", text);
    th.scope = "col";
    tr.append(th);
  });
  head.append(tr);
  const body = node("tbody");
  rows.forEach((row, i) => {
    const line = node(
      "tr",
      emphasizeLast && i === rows.length - 1 ? "highlight-row" : "",
    );
    row.forEach((value) => line.append(node("td", "", value)));
    body.append(line);
  });
  result.append(head, body);
  return result;
}
function chart(id, key) {
  const container = $(id);
  container.replaceChildren();
  Object.entries(state.result.runs).forEach(([policy, run]) => {
    const value = run.metrics[key];
    const row = node(
      "div",
      `chart-row${policy === "commonlens" ? " emphasis" : ""}`,
    );
    const bar = node("progress");
    bar.max = 1;
    bar.value = value ?? 0;
    bar.setAttribute("aria-label", `${run.label}: ${fmt(value)}`);
    row.append(node("span", "", run.label), bar, node("span", "", fmt(value)));
    container.append(row);
  });
}
function render() {
  if (!state.result) return;
  renderFeed("left-feed", $("left-policy").value);
  renderFeed("right-feed", $("right-policy").value);
  const right = state.result.runs[$("right-policy").value];
  $("comparison-summary").textContent =
    `${right.metrics.candidate_count} of ${state.dataset.items.length} posts eligible · ${state.result.request.k} requested per feed`;
  compareToDefaults($("right-policy").value, right);
  $("warnings").replaceChildren(
    ...state.result.warnings.map((text) => node("p", "", text)),
  );
  const rows = Object.values(state.result.runs).map((run) => {
    const m = run.metrics;
    return [
      run.label,
      m.count,
      fmt(m.mean_relevance),
      m.unique_sources,
      fmt(m.source_hhi),
      m.unique_perspectives,
      fmt(m.text_diversity),
      fmt(m.mean_quality),
      pct(m.quality_annotation_coverage),
      fmt(m.mean_hostility),
      pct(m.hostility_annotation_coverage),
    ];
  });
  $("metric-table").replaceChildren(
    table(
      [
        "Method",
        "Posts",
        "Relevance",
        "Sources",
        "Source HHI",
        "Perspectives",
        "Text diversity",
        "Evidence",
        "Evidence labels",
        "Hostility",
        "Hostility labels",
      ],
      rows,
      true,
    ),
    node(
      "p",
      "table-note",
      "Each row describes selected posts. Sources count distinct source names. Perspectives count distinct supplied topic–position pairs. Text diversity averages one minus cosine similarity over all selected pairs. Relevance averages all posts. Evidence and hostility means exclude missing labels. Label percentages show the share of selected posts with that annotation. A dash means the measure is unavailable.",
    ),
  );
  chart("hhi-chart", "source_hhi");
  chart("relevance-chart", "mean_relevance");
  updateFeedback();
}
function updateFeedback() {
  $("feedback-count").textContent =
    `${state.feedback.length} ${$("storage-warning").hidden ? "saved" : "in-memory"} ratings across your local datasets.`;
}
function encodeSession(value) {
  const text = JSON.stringify(value);
  if (new Blob([text]).size > sessionLimit)
    throw new Error(
      "Session exceeds 5 MB. Export individual assessments or use a smaller collection.",
    );
  return text;
}
function download(name, object) {
  const text =
    typeof object === "string" ? object : JSON.stringify(object, null, 2);
  const blob = new Blob([text], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = node("a");
  a.href = url;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function exportResult() {
  if (state.result)
    download("commonlens-comparison.json", {
      ...state.result,
      displayed: {
        left: $("left-policy").value,
        right: $("right-policy").value,
      },
    });
}

function readingSettings() {
  return {
    ...controls(),
    displayed: { left: $("left-policy").value, right: $("right-policy").value },
  };
}
function restoreControls(reading) {
  $("profile").value = reading.profile_id;
  $("query").value = reading.query;
  $("feed-size").value = reading.k;
  $("source_cap").value = reading.options.source_cap;
  $("left-policy").value = reading.displayed.left;
  $("right-policy").value = reading.displayed.right;
  for (const key of optionKeys) {
    $(key).value = reading.options[key];
    $(key + "-value").textContent = pct(reading.options[key]);
  }
  for (const input of document.querySelectorAll("#topics input"))
    input.checked = reading.topics.includes(input.value);
}
// Dataset changes happen only at explicit replacement or addition. Compare
// editable content on demand, including query drafts and notes on hidden items.
function workSnapshot() {
  return JSON.stringify([readingSettings(), inspector.assessments()]);
}
function confirmDiscard() {
  return (
    !state.dataset ||
    savedWork === workSnapshot() ||
    window.confirm(
      "Replace this collection and discard unsaved changes? Cancel to save your session first.",
    )
  );
}
function beginImport() {
  datasetImport?.abort();
  datasetImport = new AbortController();
  resetError();
  return datasetImport.signal;
}
async function openSession(event) {
  const file = event.target.files[0];
  if (!file) return;
  event.target.value = "";
  const signal = beginImport();
  try {
    if (!file.size || file.size > sessionLimit)
      throw new Error("Choose a nonempty CommonLens session file up to 5 MB.");
    // Send raw JSON to the loopback validator so duplicate keys are detectable.
    const text = new TextDecoder("utf-8", { fatal: true }).decode(
      await file.arrayBuffer(),
    );
    if (signal.aborted) return;
    const { session, comparison } = await api("/api/session", text, signal);
    if (signal.aborted || !confirmDiscard()) return;
    useDataset(session.dataset, true, session.assessments, session.settings);
    present(comparison);
    toast("Session opened. Feeds recalculated from your saved settings.");
  } catch (error) {
    if (!signal.aborted) showError("Could not open session. " + error.message);
  }
}
async function saveSession() {
  const snapshot = workSnapshot();
  const envelope = {
    format: "commonlens-session",
    schema_version: 1,
    version: state.version,
    dataset: state.dataset,
    settings: readingSettings(),
    assessments: inspector.assessments(),
  };
  saving = new AbortController();
  const { signal } = saving;
  $("save-session").disabled = true;
  resetError();
  try {
    const { session, comparison } = await api(
      "/api/session",
      encodeSession(envelope),
      signal,
    );
    if (signal.aborted) return;
    download("commonlens-session.json", encodeSession(session));
    savedWork = snapshot;
    // A typed query can be saved before Enter. Show the same comparison that
    // reopening will produce, unless the reader has since edited the controls.
    if (
      snapshot === workSnapshot() &&
      state.result?.request.query !== comparison.request.query
    ) {
      resetSweep();
      present(comparison);
    }
    toast("Download requested. Check your downloads for the session file.");
  } catch (error) {
    if (!signal.aborted) showError("Could not save session. " + error.message);
  } finally {
    if (!signal.aborted) $("save-session").disabled = false;
  }
}
function setupPassages() {
  const dialog = $("passage-dialog");
  const form = $("passage-form");
  const topic = $("passage-topic");
  const include = $("include-topic");
  const submit = $("passage-submit");
  const error = $("passage-error");
  const status = $("passage-status");
  function interestChoice() {
    const name = topic.value.trim();
    const profile = state.dataset?.profiles.find(
      (p) => p.id === $("profile").value,
    );
    const known = profile && Object.hasOwn(profile.interests, name);
    $("interest-choice").hidden = known || (profile && !name);
    include.checked = false;
    include.required = !profile;
    $("interest-label").textContent = profile
      ? "Include this topic in the feed and select equal interest in all topics. Otherwise keep my current profile and filters."
      : "Use this topic as my starting interest (required).";
  }
  topic.oninput = interestChoice;
  function clearForm() {
    form.reset();
    form.inert = false;
    submit.disabled = false;
    error.hidden = true;
    error.textContent = "";
    $("passage-extra").open = false;
    $("passage-topics").replaceChildren();
  }
  dialog.onclose = () => {
    if (!dialog.open) clearForm();
  };
  $("add-passage").onclick = () => {
    datasetImport?.abort();
    clearForm();
    const topics = new Set(state.dataset?.items.map((post) => post.topic));
    $("passage-topics").replaceChildren(
      ...[...topics].sort().map((name) => {
        const option = node("option");
        option.value = name;
        return option;
      }),
    );
    interestChoice();
    dialog.showModal();
    dialog.scrollTop = 0;
  };
  $("passage-cancel").onclick = () => dialog.close();
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (submit.disabled) return;
    const signal = beginImport();
    const passage = Object.fromEntries(new FormData(form));
    passage.published_at += "T00:00:00Z";
    submit.disabled = true;
    form.inert = true;
    error.hidden = true;
    try {
      const added = await api(
        "/api/passage",
        {
          dataset: state.dataset,
          passage,
          include_topic: include.checked,
        },
        signal,
      );
      if (signal.aborted || !dialog.open) return;
      const reading = state.dataset && readingSettings();
      if (reading && added.profile_id) {
        reading.profile_id = added.profile_id;
        const name = added.dataset.items.find(
          (p) => p.id === added.item_id,
        ).topic;
        if (!reading.topics.includes(name)) reading.topics.push(name);
      }
      useDataset(added.dataset, true, inspector.assessments(), reading);
      savedWork = null;
      dialog.close();
      status.hidden = false;
      status.textContent = "Passage added to this collection.";
      const refreshed = await run(added.item_id);
      if (refreshed) {
        if (!refreshed.eligible)
          status.textContent +=
            " Outside the current filters. Check the topic, starting interests and minimum relevance.";
        else if (
          !["left-policy", "right-policy"].some((id) => {
            const policy = $(id).value;
            const feed =
              policy === "baseline"
                ? state.result.baseline
                : state.result.runs[policy];
            return feed.items.some((post) => post.id === added.item_id);
          })
        )
          status.textContent +=
            " Eligible, but outside the displayed feeds. Try more posts per feed or a different source limit.";
      }
    } catch (exc) {
      if (signal.aborted) return;
      error.textContent = exc.message;
      error.hidden = false;
      error.scrollIntoView({ block: "nearest" });
    } finally {
      if (!signal.aborted) {
        submit.disabled = false;
        form.inert = false;
      }
    }
  };
}

async function init() {
  try {
    const bootstrap = await api("/api/bootstrap");
    inspector = createInspector(bootstrap.provider);
    state.version = bootstrap.version;
    state.original = bootstrap.dataset;
    state.dataset = structuredClone(state.original);
    state.policies = bootstrap.policies;
    state.defaults = bootstrap.defaults;
    try {
      const stored = JSON.parse(localStorage.getItem(feedbackKey) || "[]");
      state.feedback = Array.isArray(stored)
        ? stored.filter(
            (x) =>
              x &&
              typeof x.item_id === "string" &&
              typeof x.dataset_fingerprint === "string" &&
              typeof x.useful === "boolean",
          )
        : [];
    } catch {
      state.feedback = [];
      storageWarning(
        "Could not load saved ratings. New ratings may be available only in this tab.",
      );
    }
    ["left-policy", "right-policy"].forEach((id) => {
      Object.entries(state.policies).forEach(([value, label]) => {
        const opt = node("option", "", label);
        opt.value = value;
        $(id).append(opt);
      });
      $(id).addEventListener("change", render);
    });
    const defaults = node("option", "", "Default CommonLens");
    defaults.value = "baseline";
    $("left-policy").append(defaults);
    $("left-policy").value = "engagement";
    $("right-policy").value = "commonlens";
    fillDataset();
    resetControls();
    savedWork = workSnapshot();
    for (const id of [
      "new-collection",
      "add-passage",
      "save-session",
      "open-session",
    ])
      $(id).disabled = false;
    $("new-collection").onclick = () => {
      if (!confirmDiscard()) return;
      datasetImport?.abort();
      useDataset(null, true);
      resetControls();
      $("left-policy").value = "engagement";
      $("right-policy").value = "commonlens";
      $("add-passage").focus();
    };
    setupPassages();
    $("save-session").onclick = saveSession;
    $("open-session").onclick = () => $("session-file").click();
    $("session-file").onchange = openSession;
    $("settings-toggle").addEventListener("click", () => {
      const expanded = $("settings-panel").classList.toggle("open");
      $("settings-toggle").setAttribute("aria-expanded", String(expanded));
      $("settings-toggle").textContent = expanded
        ? "Close feed settings −"
        : "Adjust feed settings +";
    });
    optionKeys.forEach((key) => {
      $(key).addEventListener("input", () => {
        $(`${key}-value`).textContent = pct(Number($(key).value));
      });
      $(key).addEventListener("change", run);
    });
    $("run").addEventListener("click", run);
    $("profile").addEventListener("change", () => {
      $("query").value = state.dataset.profiles.find(
        (p) => p.id === $("profile").value,
      ).query;
      run();
    });
    $("feed-size").addEventListener("change", run);
    $("source_cap").addEventListener("change", run);
    $("query").addEventListener("keydown", (event) => {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        run();
      }
    });
    $("reset-settings").addEventListener("click", () => {
      $("left-policy").value = "engagement";
      $("right-policy").value = "commonlens";
      resetControls();
      fillDataset();
      run();
    });
    $("show-baseline").addEventListener("click", () => {
      $("left-policy").value = "baseline";
      render();
    });
    $("restore-baseline").addEventListener("click", () => {
      $("right-policy").value = "commonlens";
      resetControls(true);
      run();
    });
    document.querySelectorAll(".nav-button").forEach((button) =>
      button.addEventListener("click", () => {
        document.querySelectorAll(".page-panel").forEach((panel) => {
          panel.hidden = panel.id !== button.dataset.tab;
        });
        document.querySelectorAll(".nav-button").forEach((b) => {
          b.classList.toggle("active", b === button);
          b.removeAttribute("aria-current");
        });
        button.setAttribute("aria-current", "page");
      }),
    );
    $("export-results").addEventListener("click", exportResult);
    $("export-benchmark").addEventListener("click", exportResult);
    $("download-data").addEventListener("click", () =>
      download("commonlens-dataset.json", state.dataset),
    );
    $("export-feedback").addEventListener("click", () =>
      download("commonlens-feedback.json", {
        schema_version: 1,
        purpose: "Local convenience feedback, not randomized study data",
        ratings: state.feedback,
      }),
    );
    $("clear-feedback").addEventListener("click", () => {
      state.feedback = [];
      try {
        localStorage.removeItem(feedbackKey);
        storageWarning("");
        toast("Your local ratings were cleared.");
      } catch {
        storageWarning(
          "Ratings cleared from this tab only. Browser storage could not be cleared.",
        );
      }
      render();
    });
    $("reset-data").addEventListener("click", () => {
      if (!confirmDiscard()) return;
      datasetImport?.abort();
      useDataset(structuredClone(state.original), false);
      run();
    });
    $("import-file").addEventListener("change", async (event) => {
      const file = event.target.files[0];
      if (!file) return;
      event.target.value = "";
      const signal = beginImport();
      try {
        if (file.size > 1500000)
          throw new Error(
            "Choose a dataset smaller than 1.5 MB (maximum 1,000 posts).",
          );
        const text = await file.text();
        if (signal.aborted) return;
        let payload;
        if (file.name.toLowerCase().endsWith(".csv"))
          payload = { format: "csv", text };
        else if (file.name.toLowerCase().endsWith(".json"))
          payload = { format: "json", dataset: JSON.parse(text) };
        else throw new Error("Choose a .json or .csv file.");
        const imported = await api("/api/import", payload, signal);
        if (signal.aborted || !confirmDiscard()) return;
        useDataset(imported.dataset, true);
        if (await run()) toast("Dataset imported into this local session.");
      } catch (error) {
        if (!signal.aborted) showError(error);
      }
    });
    $("run-sweep").addEventListener("click", async () => {
      const sequence = state.sequence;
      $("run-sweep").disabled = true;
      resetError();
      try {
        const result = await api("/api/sweep", request());
        if (sequence !== state.sequence) return;
        $("sweep-output").replaceChildren(
          table(
            [
              "Exploration",
              "Posts",
              "Relevance",
              "Sources",
              "Source HHI",
              "Perspectives",
              "Text diversity",
              "Hostility",
            ],
            result.rows.map((row) => [
              pct(row.exploration),
              row.count,
              fmt(row.mean_relevance),
              row.unique_sources,
              fmt(row.source_hhi),
              row.unique_perspectives,
              fmt(row.text_diversity),
              fmt(row.mean_hostility),
            ]),
          ),
          node(
            "p",
            "table-note",
            "Only the exploration weight varies. Each row uses the selected posts, with the same measures as the policy table above.",
          ),
        );
      } catch (error) {
        if (sequence === state.sequence) showError(error);
      } finally {
        $("run-sweep").disabled = !state.dataset;
      }
    });
    await run();
  } catch (error) {
    showError(error);
  }
}
init();
