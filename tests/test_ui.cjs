// DOM integration checks with the real Python ranking engine behind fetch.
// This does not verify browser layout or rendering.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { execFileSync } = require("node:child_process");
const { join } = require("node:path");
const { JSDOM } = require("jsdom");

const root = join(__dirname, "..");
const python = process.env.COMMONLENS_PYTHON || "python";
const source = ["inspection.js", "app.js"]
  .map((name) => readFileSync(join(root, "commonlens/web", name), "utf8"))
  .join("\n");
const html = readFileSync(join(root, "commonlens/web/index.html"), "utf8");
const dataset = JSON.parse(
  readFileSync(join(root, "commonlens/data/demo.json"), "utf8"),
);
const bridge = `import json,sys
from commonlens.data import load_demo,parse_dataset,parse_csv
from commonlens.models import Options
from commonlens.experiment import compare,sweep
p=json.load(sys.stdin)
d=parse_dataset(p['body']['dataset']) if 'dataset' in p['body'] else load_demo()
b=p['body']; o=Options.from_dict(b.get('options'))
if p['path']=='/api/sweep':
 r={'rows':sweep(d,b.get('profile_id'),b.get('k',12),o,b.get('query'),b.get('topics'))}
elif p['path']=='/api/import':
 r={'dataset':(parse_csv(b['text']) if b['format']=='csv' else parse_dataset(b['dataset'])).to_dict()}
elif p['path']=='/api/session':
 from commonlens.session import session_request
 r=session_request(b)
elif p['path']=='/api/passage':
 from commonlens.session import passage_request
 r=passage_request(b)
elif p['path']=='/api/inspect':
 from commonlens.server import inspect_request
 assert not b.get("contextual")
 r={'assessment':inspect_request(d,b)}
else:
 r=compare(d,b.get('profile_id'),b.get('k',12),o,b.get('query'),b.get('topics'))
print(json.dumps(r))`;

const bootstrap = {
  dataset,
  version: "0.5.0",
  policies: {
    chronological: "Chronological",
    engagement: "Engagement proxy",
    relevance: "Relevance only",
    diversity: "Text diversity (MMR)",
    commonlens: "CommonLens",
  },
  defaults: {
    exploration: 0.35,
    evidence_weight: 0.15,
    hostility_penalty: 0.25,
    bridge_weight: 0.1,
    relevance_floor: 0.05,
    source_cap: 3,
    min_ratings: 5,
  },
};

const provider = {
  ready: true,
  destination: "https://example.invalid/chat/completions",
  model: "test",
  fields: ["title", "body"],
};
function execute(path, body) {
  return JSON.parse(
    execFileSync(python, ["-c", bridge], {
      cwd: root,
      input: JSON.stringify({ path, body }),
      encoding: "utf8",
      maxBuffer: 5_000_000,
    }),
  );
}

async function until(predicate, message) {
  for (let i = 0; i < 100; i++) {
    if (predicate()) return;
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
  throw new Error(message);
}

test("real engine feeds, controls, explanations, feedback, sweep and export", async () => {
  const dom = new JSDOM(html, {
    url: "http://127.0.0.1:8765",
    runScripts: "outside-only",
  });
  const { window } = dom;
  const doc = window.document;
  const errors = [];
  window.addEventListener("error", (event) => errors.push(event.message));
  window.structuredClone = structuredClone;
  window.fetch = async (path, options) => {
    const data =
      path === "/api/bootstrap"
        ? bootstrap
        : execute(path, JSON.parse(options.body));
    return { ok: true, json: async () => data };
  };
  const downloads = [];
  window.URL.createObjectURL = (blob) => {
    downloads.push(blob);
    return "blob:test";
  };
  window.URL.revokeObjectURL = () => {};
  window.HTMLAnchorElement.prototype.click = function () {};
  try {
    window.eval(source);
    await until(
      () => doc.querySelectorAll(".post").length === 24,
      "initial feeds did not render",
    );
    assert.equal(doc.querySelector("#right-feed h2").textContent, "CommonLens");
    assert.equal(doc.querySelectorAll("#metric-table tbody tr").length, 5);
    assert.equal(
      doc.querySelectorAll("#right-feed .component-list").length,
      12,
    );
    assert.equal(doc.getElementById("error").hidden, true);
    assert.match(
      doc.querySelector("#right-feed .why-feed").textContent,
      /Largest source/,
    );
    assert.equal(doc.querySelectorAll("#changes tbody tr").length, 0);
    doc.getElementById("show-baseline").click();
    assert.equal(
      doc.querySelector("#left-feed h2").textContent,
      "Default CommonLens",
    );
    const original = doc.querySelector("#left-feed .post h3").textContent;
    const exploration = doc.getElementById("exploration");
    exploration.value = "1";
    exploration.dispatchEvent(new window.Event("change"));
    await until(
      () => doc.querySelector("#changes tbody tr"),
      "expected changed positions",
    );
    assert.equal(
      doc.querySelector("#left-feed .post h3").textContent,
      original,
    );
    doc.getElementById("restore-baseline").click();
    await until(
      () => !doc.querySelector("#changes tbody tr"),
      "baseline was not restored",
    );
    assert.equal(exploration.value, "0.35");
    const rating = doc.querySelector("#right-feed .rating-button");
    rating.click();
    assert.equal(rating.getAttribute("aria-pressed"), "true");
    assert.equal(
      JSON.parse(window.localStorage.getItem("commonlens.feedback.v1")).length,
      1,
    );
    doc.querySelector('[data-tab="benchmark"]').click();
    assert.equal(doc.getElementById("benchmark").hidden, false);
    assert.equal(doc.getElementById("explore").hidden, true);
    doc.getElementById("run-sweep").click();
    await until(
      () => doc.querySelectorAll("#sweep-output tbody tr").length === 6,
      "sweep did not render",
    );
    doc.getElementById("export-benchmark").click();
    assert.equal(downloads.length, 1);
    const profile = doc.getElementById("profile");
    profile.value = "builder";
    profile.dispatchEvent(new window.Event("change"));
    await until(
      () => !doc.getElementById("run").disabled,
      "profile comparison did not finish",
    );
    assert.match(doc.getElementById("query").value, /worker training/);
    const floor = doc.getElementById("relevance_floor");
    floor.value = "1";
    floor.dispatchEvent(new window.Event("change"));
    await until(
      () => doc.querySelectorAll(".empty-feed").length === 2,
      "empty state did not render",
    );
    doc.getElementById("reset-settings").click();
    await until(
      () => doc.querySelectorAll(".post").length === 24,
      "reset did not restore feeds",
    );
    // An invalid selection must not export or show stale results.
    const topics = [...doc.querySelectorAll("#topics input")];
    for (const input of topics) input.checked = false;
    topics[0].dispatchEvent(new window.Event("change"));
    assert.equal(doc.querySelectorAll(".post").length, 0);
    assert.equal(doc.getElementById("export-results").disabled, true);
    assert.match(
      doc.getElementById("error").textContent,
      /Choose at least one topic/,
    );
    doc.getElementById("reset-settings").click();
    await until(
      () => doc.querySelectorAll(".post").length === 24,
      "failed to recover",
    );

    // Simulate two imports where the older file is still being read.
    let complete;
    const older = new Promise((resolve) => (complete = resolve));
    const upload = doc.getElementById("import-file");
    function choose(text) {
      Object.defineProperty(upload, "files", {
        configurable: true,
        value: [{ name: "posts.json", size: 100, text }],
      });
      upload.dispatchEvent(new window.Event("change"));
    }
    choose(() => older);
    choose(async () =>
      readFileSync(join(root, "examples/reading_room.json"), "utf8"),
    );
    await until(
      () => doc.querySelectorAll(".post").length === 19,
      "newer import did not render",
    );
    complete(JSON.stringify(dataset));
    await new Promise((resolve) => setImmediate(resolve));
    assert.match(doc.getElementById("dataset-meta").textContent, /11 posts/);
    doc.getElementById("settings-toggle").click();
    assert.equal(
      doc.getElementById("settings-toggle").getAttribute("aria-expanded"),
      "true",
    );
    doc.getElementById("clear-feedback").click();
    assert.equal(window.localStorage.getItem("commonlens.feedback.v1"), null);
    window.Storage.prototype.setItem = window.Storage.prototype.removeItem =
      () => {
        throw new Error("Storage denied");
      };
    doc.querySelector("#right-feed .rating-button").click();
    assert.equal(doc.getElementById("storage-warning").hidden, false);
    assert.match(doc.getElementById("feedback-count").textContent, /in-memory/);
    doc.getElementById("clear-feedback").click();
    assert.match(
      doc.getElementById("storage-warning").textContent,
      /could not be cleared/,
    );
    assert.deepEqual(errors, []);
  } finally {
    window.close();
  }
});

test("untrusted text, offline spans and explicit single-use model consent", async () => {
  const malicious = structuredClone(dataset);
  malicious.items = malicious.items.slice(0, 1);
  malicious.items[0].title = "🦊 <img src=x onerror=window.__xss=true>";
  malicious.items[0].body =
    "Please consider this proposal.\n\nDisagreement proves disloyalty.";
  malicious.profiles = [
    { id: "reader", label: "Reader", interests: { ai_work: 1 }, query: "" },
  ];
  const dom = new JSDOM(html, {
    url: "http://127.0.0.1:8765",
    runScripts: "outside-only",
  });
  const w = dom.window;
  w.structuredClone = structuredClone;
  // Native dialog navigation runs in the Playwright check.
  w.HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  w.HTMLElement.prototype.scrollIntoView = function () {};
  const modelRequests = [];
  let scanned;
  w.fetch = async (path, options) => {
    if (path === "/api/inspect" && JSON.parse(options.body).contextual) {
      modelRequests.push(JSON.parse(options.body));
      return {
        ok: false,
        json: async () => ({ error: "<b>Model unavailable</b>" }),
      };
    }
    const data =
      path === "/api/bootstrap"
        ? { ...bootstrap, dataset: malicious, provider }
        : execute(path, { ...JSON.parse(options.body), dataset: malicious });
    if (path === "/api/inspect") scanned = structuredClone(data.assessment);
    return { ok: true, json: async () => data };
  };
  try {
    w.eval(source);
    await until(
      () => w.document.querySelectorAll(".post").length === 2,
      "one-item feeds missing",
    );
    assert.equal(
      w.document.querySelector(".post h3").textContent,
      malicious.items[0].title,
    );
    assert.equal(w.document.querySelectorAll(".post img").length, 0);
    const select = (css) => w.document.querySelector(css);
    select(".inspect-button").click();
    assert.match(select("#inspection-status").textContent, /Not analyzed/);
    assert.match(
      select("#destination").textContent,
      /title, body to https:\/\/example.invalid/,
    );
    select("#contextual").click();
    assert.equal(modelRequests.length, 0);
    select("#scan").click();
    await until(() => select("#passage mark"), "missing Unicode span");
    assert.equal(
      select("#passage mark").textContent,
      "Disagreement proves disloyalty",
    );
    assert.equal(select("#inspection img"), null);
    const note = select(".observation textarea");
    note.value = "Check who said this.";
    note.dispatchEvent(new w.Event("input"));
    let prompts = 0;
    w.confirm = () => {
      prompts++;
      return false;
    };
    select("#scan").click();
    select("#consent").click();
    select("#contextual").click();
    assert.equal(prompts, 2);
    assert.equal(modelRequests.length, 0);
    assert.equal(select("#consent").checked, false);
    // A valid import would drop the unsaved note. Declining keeps the current assessment.
    const file = JSON.stringify(scanned);
    Object.defineProperty(select("#sidecar"), "files", {
      value: [{ size: file.length, text: async () => file }],
    });
    select("#sidecar").dispatchEvent(new w.Event("change"));
    await until(() => prompts === 3, "import replacement confirmation missing");
    assert.equal(select(".observation textarea").value, "Check who said this.");
    w.confirm = () => true;
    select("#consent").click();
    select("#contextual").click();
    await until(
      () => !select("#inspection-error").hidden,
      "model error missing",
    );
    assert.equal(modelRequests.length, 1);
    assert.equal(modelRequests[0].consent, provider.destination);
    assert.equal(modelRequests[0].text_fingerprint.length, 64);
    assert.equal(select("#inspection-error b"), null);
    assert.equal(select("#consent").checked, false);
    assert.equal(select("#contextual").disabled, true);
    assert.equal(w.__xss, undefined);
  } finally {
    w.close();
  }
});

test("session restore ignores late results, preserves notes, clears consent and keeps ratings local", async () => {
  const dom = new JSDOM(html, {
    url: "http://127.0.0.1:8765",
    runScripts: "outside-only",
  });
  const w = dom.window,
    get = (css) => w.document.querySelector(css);
  Object.assign(w, { structuredClone, TextDecoder, Blob });
  w.HTMLElement.prototype.scrollIntoView = function () {};
  w.HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
  w.HTMLDialogElement.prototype.close = function () {
    this.open = false;
    this.dispatchEvent(new w.Event("close"));
  };
  w.HTMLAnchorElement.prototype.click = function () {};
  let download;
  w.URL.createObjectURL = (file) => {
    download = file;
    return "blob:test";
  };
  w.URL.revokeObjectURL = () => {};
  const item = {
    ...dataset.items[0],
    title: "🦊 <img src=x>",
    body: "A story.\n\nDisagreement proves disloyalty.",
  };
  const collection = execute("/api/import", {
    format: "json",
    dataset: {
      ...dataset,
      items: [item],
      profiles: [
        { id: "reader", label: "Reader", interests: { [item.topic]: 1 } },
      ],
    },
  }).dataset;
  const inspections = [],
    late = [];
  let hold = false;
  w.fetch = async (path, options) => {
    if (path === "/api/bootstrap")
      return {
        ok: true,
        json: async () => ({ ...bootstrap, provider, dataset: collection }),
      };
    const body = JSON.parse(options.body);
    if (path === "/api/inspect") inspections.push(body);
    const data = execute(
      path,
      path === "/api/session" ? body : { ...body, dataset: collection },
    );
    if (hold && path !== "/api/session")
      await new Promise((resolve) => late.push(resolve));
    return { ok: true, json: async () => data };
  };
  const open = (file) => {
    const input = get("#session-file");
    Object.defineProperty(input, "files", {
      configurable: true,
      value: [file],
    });
    input.dispatchEvent(new w.Event("change"));
  };
  try {
    w.eval(source);
    await until(() => get(".inspect-button"), "missing feed");
    get(".rating-button").click();
    const ratings = w.localStorage.getItem("commonlens.feedback.v1");
    get(".inspect-button").click();
    assert.equal(get("#scan").textContent.trim(), "Check explicit patterns");
    get("#scan").click();
    await until(() => get(".observation textarea"), "missing note");
    const note = "Check 👀 </textarea><img src=x>\nNew paragraph";
    get(".observation textarea").value = note;
    get(".observation textarea").dispatchEvent(new w.Event("input"));
    get("#consent").click();
    get("#inspection-close").click();
    // A failed download keeps unsaved-change protection active.
    const createURL = w.URL.createObjectURL;
    w.URL.createObjectURL = () => {
      throw new Error("Download blocked");
    };
    get("#save-session").click();
    await until(() => !get("#error").hidden, "missing save failure");
    assert.match(get("#error").textContent, /Download blocked/);
    let prompts = 0;
    w.confirm = () => {
      prompts++;
      return false;
    };
    get("#new-collection").click();
    assert.equal(prompts, 1);
    assert.ok(get(".inspect-button"));
    w.URL.createObjectURL = createURL;
    get("#save-session").click();
    await until(() => download, "missing session download");
    const file = JSON.parse(await download.text());
    assert.equal(file.assessments[item.id].findings[0].note, note);
    assert.deepEqual(Object.keys(file).sort(), [
      "assessments",
      "dataset",
      "format",
      "schema_version",
      "settings",
      "version",
    ]);
    assert.doesNotMatch(
      await download.text(),
      /example\.invalid|consent|feedback/,
    );
    get("#query").value = "new draft";
    open(new Blob([new Uint8Array([255])]));
    await until(() => !get("#error").hidden, "missing UTF-8 failure");
    open({ size: 5_000_001 });
    assert.match(get("#error").textContent, /5 MB/);
    assert.equal(prompts, 1);
    open(download);
    await until(() => prompts === 2, "missing replacement warning");
    assert.equal(get("#query").value, "new draft");
    w.confirm = () => true;
    // Simulate a transport that still delivers obsolete results after abort.
    hold = true;
    get("#relevance_floor").value = "1";
    get("#run").click();
    get(".inspect-button").click();
    get("#scan").click();
    assert.equal(late.length, 2);
    get("#inspection-close").click();
    open(download);
    await until(
      () => get("#relevance_floor").value === "0.05",
      "session load did not apply",
    );
    get(".inspect-button").click();
    late.forEach((resolve) => resolve());
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(get(".post h3").textContent, item.title);
    assert.equal(get(".observation textarea").value, note);
    assert.equal(get("img"), null);
    assert.equal(get("#consent").checked, false);
    assert.equal(get("#contextual").disabled, true);
    assert.deepEqual(
      inspections.map((x) => x.contextual),
      [false, false],
    );
    assert.equal(get(".rating-button").getAttribute("aria-pressed"), "true");
    assert.equal(w.localStorage.getItem("commonlens.feedback.v1"), ratings);
    assert.equal(w.localStorage.length, 1);

    // Reopening the form must not revive an addition the reader canceled.
    get("#inspection-close").click();
    get("#add-passage").click();
    get("#passage-title").value = "Canceled draft";
    get("#passage-body").value = "Text from the canceled request.";
    get("#passage-source").value = item.source;
    get("#passage-date").value = "2026-12-31";
    get("#passage-topic").value = item.topic;
    get("#passage-submit").click();
    assert.equal(late.length, 3);
    get("#passage-cancel").click();
    get("#add-passage").click();
    get("#passage-title").value = "Current draft";
    late.at(-1)();
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(get("#passage-dialog").open, true);
    assert.equal(get("#passage-submit").disabled, false);
    assert.equal(get("#passage-title").value, "Current draft");
    assert.match(get("#dataset-meta").textContent, /^1 post ·/);
  } finally {
    w.close();
  }
});
