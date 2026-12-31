"use strict";

// This view holds a reader's work for the current dataset, never a response
// cache. Every scan or model request starts a new analysis.
function createInspector(provider) {
  const dialog = $("inspection");
  const results = new Map();
  const questions = {
    support: "What supports the claim?",
    choice: "Can the reader question and choose?",
    treatment: "How are people treated?",
  };
  const statuses = {
    not_analyzed: "Not analyzed.",
    completed: "Analysis complete.",
    insufficient_context: "Insufficient context.",
    failed: "Analysis failed.",
    partial: "Partial result. Some observations could not be validated.",
  };
  let item, pending;

  function passage(findings) {
    // Match Python's Unicode code point offsets, including emoji and newlines.
    const chars = Array.from(item.title + "\n\n" + item.body);
    const spans = findings
      .flatMap((f) => f.spans)
      .sort((a, b) => a.start - b.start);
    let cursor = 0;
    const text = $("passage");
    text.replaceChildren();
    for (const { start, end } of spans) {
      if (end <= cursor) continue;
      text.append(
        chars.slice(cursor, start).join(""),
        node("mark", "", chars.slice(Math.max(cursor, start), end).join("")),
      );
      cursor = end;
    }
    text.append(chars.slice(cursor).join(""));
  }

  function observation(finding) {
    const card = node("article", "observation");
    card.append(
      node("h3", "", questions[finding.category]),
      node("strong", "eyebrow", pretty(finding.status)),
      node("p", "", finding.explanation),
      ...finding.spans.map((span) => node("blockquote", "", span.quote)),
      ...finding.limitations.map((text) => node("p", "subtle", text)),
    );
    const label = node("label", "", "Your reading");
    const review = node("select");
    for (const value of ["unreviewed", "accepted", "disputed"]) {
      const option = node("option", "", pretty(value));
      option.value = value;
      review.append(option);
    }
    review.value = finding.review;
    review.onchange = () => (finding.review = review.value);
    label.append(review);
    const noteLabel = node("label", "", "Optional note (up to 500 characters)");
    const note = node("textarea");
    note.value = finding.note;
    note.oninput = () => {
      if (note.value.length > 500)
        note.value = Array.from(note.value).slice(0, 500).join("");
      finding.note = note.value;
    };
    noteLabel.append(note);
    card.append(label, noteLabel);
    return card;
  }

  function render() {
    const data = results.get(item.id);
    const target = $("observations");
    target.replaceChildren();
    passage(data?.findings ?? []);
    $("inspection-export").disabled = $("inspection-clear").disabled = !data;
    $("inspection-status").textContent =
      statuses[data?.status ?? "not_analyzed"];
    if (!data) return;
    if (data.status === "completed" && !data.findings.length)
      $("inspection-status").textContent =
        "No findings within the assessed scope.";
    const p = data.provenance;
    target.append(
      node("p", "subtle", data.scope),
      ...data.limitations.map((text) => node("p", "subtle", text)),
      node(
        "p",
        "subtle",
        "External facts were not assessed. “Supported” refers only to words supporting this interpretation. Tone alone establishes neither truth nor pressure.",
      ),
      ...data.findings.map(observation),
      node(
        "p",
        "subtle",
        [
          p.analyzer + " " + p.analyzer_version,
          p.model,
          p.prompt_version && "Prompt " + p.prompt_version,
          "Rubric " + p.rubric_version,
          "Language " + data.language,
          "CommonLens " + data.version,
        ]
          .filter(Boolean)
          .join(" · "),
      ),
    );
  }

  function resetConsent() {
    $("consent").checked = false;
    $("contextual").disabled = true;
  }

  function setLanguage(language) {
    $("language").value = language === "en" ? "en" : "other";
    $("consent").disabled = language !== "en";
    resetConsent();
  }

  function busy(value) {
    $("inspection-actions").disabled = $("inspection-import").disabled = value;
    $("observations").inert = value;
    if (value)
      $("inspection-export").disabled = $("inspection-clear").disabled = true;
  }

  function confirmReplacement() {
    return (
      !results.has(item.id) ||
      window.confirm(
        "Replace this assessment, including your reviews and notes? Cancel to keep it or export it first.",
      )
    );
  }

  async function analyze(contextual = false, file = null) {
    if (!dialog.open || pending) return;
    if (
      contextual &&
      (!provider?.ready || !$("consent").checked || $("consent").disabled)
    )
      return;
    resetConsent();
    // Confirm before spending a request. Validate imports before asking to replace anything.
    if (!file && !confirmReplacement()) return;
    $("inspection-error").hidden = true;
    busy(true);
    $("inspection-status").textContent = file ? "Checking file…" : "Analyzing…";
    const controller = new AbortController();
    pending = controller;
    try {
      const body = {
        item_id: item.id,
        text_fingerprint: item.text_fingerprint,
      };
      if (state.custom) body.dataset = state.dataset;
      if (file) {
        if (file.size > 500000)
          throw new Error("Choose a JSON file under 500 KB.");
        body.assessment = JSON.parse(await file.text());
      } else {
        body.language = $("language").value;
        body.contextual = contextual;
        if (contextual) body.consent = provider.destination;
      }
      const result = await api("/api/inspect", body, controller.signal);
      if (!controller.signal.aborted && dialog.open) {
        if (file && !confirmReplacement()) return;
        results.set(item.id, result.assessment);
        setLanguage(result.assessment.language);
      }
    } catch (error) {
      if (controller.signal.aborted) return;
      $("inspection-error").textContent = error.message;
      $("inspection-error").hidden = false;
    } finally {
      if (!controller.signal.aborted) {
        pending = null;
        busy(false);
        render();
        $("inspection-status").scrollIntoView({ block: "nearest" });
      }
    }
  }

  $("destination").textContent = provider?.ready
    ? `Send ${provider.fields.join(", ")} to ${provider.destination} (${provider.model}). Results may vary. Check the provider's data policy before sending.`
    : provider?.error || "No model configured on this server.";
  $("provider-actions").hidden = !provider?.ready;
  $("consent").onchange = () =>
    ($("contextual").disabled = !$("consent").checked);
  $("language").onchange = () => setLanguage($("language").value);
  $("scan").onclick = () => analyze();
  $("contextual").onclick = () => analyze(true);
  $("inspection-import").onclick = () => $("sidecar").click();
  $("sidecar").onchange = (event) => {
    const file = event.target.files[0];
    if (file) analyze(false, file);
    event.target.value = "";
  };
  $("inspection-export").onclick = () =>
    download("commonlens-inspection.json", results.get(item.id));
  $("inspection-clear").onclick = () => {
    results.delete(item.id);
    $("inspection-error").hidden = true;
    resetConsent();
    render();
    $("scan").focus();
  };
  $("inspection-close").onclick = () => dialog.close();
  function clearDialog() {
    pending?.abort();
    pending = null;
    item = null;
    resetConsent();
    $("passage").replaceChildren();
    $("observations").replaceChildren();
    $("inspection-error").textContent = "";
    $("inspection-status").textContent = "";
    $("provider").open = false;
  }
  dialog.onclose = () => {
    if (!dialog.open) clearDialog();
  };
  return {
    open(post) {
      pending?.abort();
      pending = null;
      item = post;
      if (results.get(item.id)?.text_fingerprint !== post.text_fingerprint)
        results.delete(item.id);
      setLanguage(results.get(item.id)?.language ?? "en");
      $("inspection-error").hidden = true;
      $("provider").open = false;
      busy(false);
      render();
      dialog.showModal();
      dialog.scrollTop = 0;
      $("passage").scrollTop = 0;
    },
    assessments() {
      return Object.fromEntries(results);
    },
    reset(assessments = {}) {
      if (dialog.open) dialog.close();
      clearDialog();
      results.clear();
      for (const [key, assessment] of Object.entries(assessments))
        results.set(key, assessment);
    },
  };
}
