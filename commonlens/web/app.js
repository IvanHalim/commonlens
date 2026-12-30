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
  labels[s] || s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
const fmt = (n, places = 2) => (n == null ? "—" : Number(n).toFixed(places));
const pct = (n) => (n == null ? "—" : Math.round(n * 100) + "%");
const optionKeys = [
  "exploration",
  "evidence_weight",
  "hostility_penalty",
  "bridge_weight",
  "relevance_floor",
];
const state = {
  dataset: null,
  original: null,
  custom: false,
  policies: {},
  defaults: {},
  result: null,
  sequence: 0,
  feedback: [],
};
let controller, toastTimer;
const feedbackKey = "commonlens.feedback.v1";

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
          body: JSON.stringify(body),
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
function request() {
  const topics = [...document.querySelectorAll("#topics input:checked")].map(
    (input) => input.value,
  );
  if (!topics.length)
    throw new Error("Choose at least one topic before running the comparison.");
  const result = {
    profile_id: $("profile").value,
    k: Number($("feed-size").value),
    query: $("query").value,
    topics,
    options: settings(),
  };
  if (state.custom) result.dataset = state.dataset;
  return result;
}
function fillDataset() {
  $("profile").replaceChildren();
  state.dataset.profiles.forEach((p) => {
    const opt = node("option", "", p.label);
    opt.value = p.id;
    $("profile").append(opt);
  });
  $("query").value = state.dataset.profiles[0].query;
  $("topics").replaceChildren();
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
  $("dataset-meta").textContent =
    `${state.dataset.items.length} posts · ${new Set(state.dataset.items.map((x) => x.topic)).size} topics · ${state.dataset.dataset.kind}`;
  $("data-notice").textContent =
    state.dataset.dataset.kind === "synthetic"
      ? "Synthetic sandbox: every post, source, score and audience rating is fictional. These results demonstrate behavior, not real-world effectiveness."
      : "Imported dataset: annotations and source claims are supplied inputs. Review provenance and missing labels before interpreting the results.";
  $("reset-data").hidden = !state.custom;
  $("sweep-output").replaceChildren(
    node(
      "p",
      "empty-note",
      "Run a sweep to inspect the relevance–diversity trade-off.",
    ),
  );
}
function resetControls() {
  optionKeys.forEach((key) => {
    $(key).value = state.defaults[key];
    $(`${key}-value`).textContent = pct(state.defaults[key]);
  });
  $("source_cap").value = state.defaults.source_cap;
  $("feed-size").value = "12";
}
async function run() {
  const sequence = ++state.sequence;
  controller?.abort();
  controller = new AbortController();
  resetError();
  $("run").disabled = true;
  $("run").textContent = "Comparing…";
  try {
    const result = await api("/api/compare", request(), controller.signal);
    if (sequence !== state.sequence) return;
    state.result = result;
    render();
  } catch (error) {
    if (error.name !== "AbortError" && sequence === state.sequence)
      showError(error);
  } finally {
    if (sequence === state.sequence) {
      $("run").disabled = false;
      $("run").textContent = "Refresh comparison ↗";
    }
  }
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
      policy === "commonlens" ? "EXPERIMENTAL" : "BASELINE",
    ),
  );
  const metrics = node("div", "metric-strip");
  [
    [runData.metrics.unique_sources, "sources"],
    [runData.metrics.unique_perspectives, "topic–perspectives"],
    [pct(runData.metrics.mean_relevance), "relevance proxy"],
  ].forEach(([value, label]) => {
    const cell = node("div");
    cell.append(node("strong", "", value), node("span", "", label));
    metrics.append(cell);
  });
  header.append(top, metrics);
  return header;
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
  } catch {
    toast(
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
  updateFeedback();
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
    `Evidence annotation: ${fmt(item.quality)} · Hostility annotation: ${fmt(item.hostility)}. ${item.annotation_note || "No annotation provenance supplied."}`,
  );
  detail.append(reasons, terms, annotation);
  const feedback = node("div", "feedback-row");
  feedback.append(node("span", "", "Worth your time?"));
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
  const data = state.result.runs[policy];
  const container = $(containerId);
  container.replaceChildren(feedHeader(data, policy));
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
  const left = state.result.runs[$("left-policy").value],
    right = state.result.runs[$("right-policy").value];
  $("comparison-summary").textContent =
    `${left.metrics.candidate_count} shared candidates · ${left.items.length} / ${right.items.length} posts selected · Scores are proxies; inspect the trade-offs.`;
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
      "Evidence and hostility are supplied annotations. Means exclude missing labels; coverage is shown separately. Perspectives are distinct topic–position pairs, not a count of political identities. Text diversity measures lexical difference, not viewpoint difference. All metrics are descriptive.",
    ),
  );
  chart("hhi-chart", "source_hhi");
  chart("relevance-chart", "mean_relevance");
  updateFeedback();
}
function updateFeedback() {
  $("feedback-count").textContent =
    `${state.feedback.length} saved ratings across your local datasets.`;
}
function download(name, object) {
  const blob = new Blob([JSON.stringify(object, null, 2)], {
    type: "application/json",
  });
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
  if (state.result) download("commonlens-comparison.json", state.result);
}

async function init() {
  try {
    const bootstrap = await api("/api/bootstrap");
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
    }
    ["left-policy", "right-policy"].forEach((id) => {
      Object.entries(state.policies).forEach(([value, label]) => {
        const opt = node("option", "", label);
        opt.value = value;
        $(id).append(opt);
      });
      $(id).addEventListener("change", render);
    });
    $("left-policy").value = "engagement";
    $("right-policy").value = "commonlens";
    fillDataset();
    resetControls();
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
      resetControls();
      fillDataset();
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
      } catch {
        /* in-memory fallback */
      }
      render();
      toast("Your local ratings were cleared.");
    });
    $("reset-data").addEventListener("click", () => {
      state.dataset = structuredClone(state.original);
      state.custom = false;
      fillDataset();
      run();
    });
    $("import-file").addEventListener("change", async (event) => {
      const file = event.target.files[0];
      if (!file) return;
      resetError();
      try {
        if (file.size > 1500000)
          throw new Error(
            "Choose a dataset smaller than 1.5 MB (maximum 1,000 posts).",
          );
        const text = await file.text();
        let payload;
        if (file.name.toLowerCase().endsWith(".csv"))
          payload = { format: "csv", text };
        else if (file.name.toLowerCase().endsWith(".json"))
          payload = { format: "json", dataset: JSON.parse(text) };
        else throw new Error("Choose a .json or .csv file.");
        const imported = await api("/api/import", payload);
        state.dataset = imported.dataset;
        state.custom = true;
        fillDataset();
        await run();
        toast("Dataset imported into this local session.");
      } catch (error) {
        showError(error);
      } finally {
        event.target.value = "";
      }
    });
    $("run-sweep").addEventListener("click", async () => {
      $("run-sweep").disabled = true;
      resetError();
      try {
        const result = await api("/api/sweep", request());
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
            "Higher exploration is not guaranteed to improve every metric. Other weights and the source cap remain fixed.",
          ),
        );
      } catch (error) {
        showError(error);
      } finally {
        $("run-sweep").disabled = false;
      }
    });
    await run();
  } catch (error) {
    showError(error);
  }
}
init();
