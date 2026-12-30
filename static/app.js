// TracePilot page logic: load samples, send the clues to Flask, show the report.

// A short way to find an element by its id.
const byId = (id) => document.getElementById(id);

const FIELDS = ["alerts", "logs", "changes"];
let incidents = [];

// ---------- Showing one state at a time ----------

// The right side shows exactly one of these: empty, loading or report.
function showState(name) {
  for (const state of ["empty", "loading", "report"]) {
    byId(state).hidden = state !== name;
  }
}

function showError(message) {
  byId("error").textContent = message;
  byId("error").hidden = !message;
}

// ---------- Sample incidents ----------

async function loadSamples() {
  try {
    const response = await fetch("/incidents");
    if (!response.ok) throw new Error();
    incidents = await response.json();
    for (const incident of incidents) {
      byId("sample").add(new Option(incident.title, incident.id));
    }
  } catch {
    showError("The samples couldn't be loaded. You can still paste your own clues.");
  }
}

function fillSample() {
  const incident = incidents.find((item) => item.id === byId("sample").value);
  for (const field of FIELDS) {
    byId(field).value = incident ? incident[field].join("\n") : "";
  }
  showError("");
  showState("empty");
}

// ---------- Drawing the report ----------

// textContent treats everything as plain text, so code hidden in a log can't run.
function makeElement(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text) element.textContent = text;
  return element;
}

function drawFact(fact) {
  const item = makeElement("li", "proven");
  item.append(makeElement("code", "", fact.quote));
  item.append(makeElement("span", "source", `Found in your ${fact.source}`));
  return item;
}

function drawCause(cause) {
  const ruledOut = cause.label.startsWith("Ruled out");
  const item = makeElement("li", ruledOut ? "ruled-out" : "possible");
  item.append(makeElement("h3", "", cause.text));
  item.append(makeElement("strong", "", cause.label));
  item.append(makeElement("p", "", cause.label_reason));
  return item;
}

function drawReport(report, isExample) {
  byId("example-note").hidden = !isExample;
  byId("facts").replaceChildren(...report.facts.map(drawFact));
  byId("causes").replaceChildren(...report.causes.map(drawCause));
  byId("checks").replaceChildren(
    ...report.causes.map((cause) => makeElement("li", "", cause.next_check))
  );
  showState("report");
}

async function showExample() {
  const response = await fetch("/static/example_report.json");
  drawReport(await response.json(), true);
}

// ---------- Analysing ----------

async function analyse(event) {
  event.preventDefault(); // Stop the browser from reloading the page.
  showError("");
  showState("loading");
  byId("analyse").disabled = true;
  byId("analyse").textContent = "Analysing incident";

  const clues = {};
  for (const field of FIELDS) clues[field] = byId(field).value;

  try {
    const response = await fetch("/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(clues),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    drawReport(result, false);
  } catch (error) {
    // A TypeError or SyntaxError means we never got a proper answer from Flask.
    const lostServer = error instanceof TypeError || error instanceof SyntaxError;
    showError(lostServer ? "The server didn't answer properly. Check that python app.py is running, then try again." : error.message);
    showState("empty");
  } finally {
    byId("analyse").disabled = false;
    byId("analyse").textContent = "Analyse incident";
  }
}

// ---------- Connect the buttons to the functions ----------

byId("sample").addEventListener("change", fillSample);
byId("incident-form").addEventListener("submit", analyse);
byId("show-example").addEventListener("click", showExample);
loadSamples();
