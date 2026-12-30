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
const source = readFileSync(join(root, "commonlens/web/app.js"), "utf8");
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
        version: "0.1.0",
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
    doc.getElementById("settings-toggle").click();
    assert.equal(
      doc.getElementById("settings-toggle").getAttribute("aria-expanded"),
      "true",
    );
    doc.getElementById("clear-feedback").click();
    assert.equal(window.localStorage.getItem("commonlens.feedback.v1"), null);
    assert.deepEqual(errors, []);
  } finally {
    window.close();
  }
});

test("untrusted imported text is displayed literally", async () => {
  const malicious = structuredClone(dataset);
  malicious.items = malicious.items.slice(0, 1);
  malicious.items[0].title = '<img src=x onerror="window.__xss=true">';
  malicious.profiles = [
    { id: "reader", label: "Reader", interests: { ai_work: 1 }, query: "" },
  ];
  const dom = new JSDOM(html, {
    url: "http://127.0.0.1:8765",
    runScripts: "outside-only",
  });
  const w = dom.window;
  w.structuredClone = structuredClone;
  w.fetch = async (path, options) => {
    const data =
      path === "/api/bootstrap"
        ? {
            dataset: malicious,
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
    assert.equal(w.__xss, undefined);
  } finally {
    w.close();
  }
});
