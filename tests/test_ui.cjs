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
elif p['path']=='/api/inspect':
 from commonlens.server import inspect_request
 assert not b.get("contextual")
 r={'assessment':inspect_request(d,b)}
else:
 r=compare(d,b.get('profile_id'),b.get('k',12),o,b.get('query'),b.get('topics'))
print(json.dumps(r))`;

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
    let data;
    if (path === "/api/bootstrap")
      data = {
        dataset,
        version: "0.3.0",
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
    else
      data = JSON.parse(
        execFileSync(python, ["-c", bridge], {
          cwd: root,
          input: JSON.stringify({ path, body: JSON.parse(options.body) }),
          encoding: "utf8",
          maxBuffer: 5_000_000,
        }),
      );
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
  const provider = {
    ready: true,
    destination: "https://example.invalid/chat/completions",
    model: "test",
    fields: ["title", "body"],
  };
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
        ? {
            dataset: malicious,
            provider,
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
          }
        : JSON.parse(
            execFileSync(python, ["-c", bridge], {
              cwd: root,
              input: JSON.stringify({
                path,
                body: { ...JSON.parse(options.body), dataset: malicious },
              }),
              encoding: "utf8",
            }),
          );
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
