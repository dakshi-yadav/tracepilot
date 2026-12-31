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

// Select one line in an input box and scroll to it.
function findInClues(event) {
  const box = byId(event.source);
  const lines = box.value.split("\n");
  const from = lines.slice(0, event.line - 1).join("\n").length + (event.line > 1 ? 1 : 0);
  box.focus();
  box.setSelectionRange(from, from + (lines[event.line - 1] || "").length);
  box.scrollTop = (event.line - 3) * parseFloat(getComputedStyle(box).lineHeight);
}

function drawEvent(event, startId) {
  const item = makeElement("li", `event ${event.type}`);
  if (event.id === startId) item.classList.add("start");
  const button = makeElement("button");
  button.type = "button";
  button.append(makeElement("time", "", event.time.slice(11)));
  const words = makeElement("span", "", event.text);
  if (event.note) words.append(makeElement("small", "", event.note));
  button.append(words);
  button.addEventListener("click", () => findInClues(event));
  item.append(button);
  return item;
}

function drawTimeline(timeline) {
  const { events, untimed, start_id: startId } = timeline;

  // Show the date once, above the first event of each day.
  const rows = [];
  let day = "";
  for (const event of events) {
    if (event.time.slice(0, 10) !== day) {
      day = event.time.slice(0, 10);
      rows.push(makeElement("li", "day", day));
    }
    rows.push(drawEvent(event, startId));
  }
  byId("timeline").replaceChildren(...rows);

  byId("start").replaceChildren(
    ...events.map((event) => new Option(`${event.time.slice(11)}  ${event.text}`, event.id))
  );
  if (startId) byId("start").value = startId;
  else byId("start").selectedIndex = -1;

  byId("timeline-hint").textContent = events.length
    ? "Click an event to find it in your clues."
    : "No line starts with a full date and time, such as 2026-12-31T23:40:12.";
  byId("start").disabled = events.length === 0;
  byId("untimed").replaceChildren(
    ...untimed.map((event) => makeElement("li", "", `${event.source}, line ${event.line}: ${event.quote}`))
  );
  byId("untimed-box").hidden = untimed.length === 0;
}

function drawLink(link) {
  const item = makeElement("li", "possible");
  const title = makeElement("a", "", link.title);
  title.href = link.url;
  title.target = "_blank";
  title.rel = "noopener noreferrer";
  item.append(title);
  item.append(makeElement("span", "kind", `${link.kind} on ${new URL(link.url).hostname}`));
  item.append(makeElement("p", "", link.snippet));
  return item;
}

function drawWeb(web) {
  byId("web-query").textContent = web.query ? `Searched for: ${web.query}` : "";
  byId("web-message").textContent = web.message;
  byId("links").replaceChildren(...web.links.map(drawLink));
}

// Draw only the parts that the report contains.
function drawReport(report, isExample) {
  byId("example-note").hidden = !isExample;
  byId("timeline-section").hidden = !report.timeline;
  byId("web-section").hidden = !report.web;
  byId("diagnosis-section").hidden = !report.causes;
  if (report.timeline) drawTimeline(report.timeline);
  if (report.web) drawWeb(report.web);
  if (report.causes) drawDiagnosis(report);
  showState("report");
}

function drawDiagnosis(report) {
  byId("facts").replaceChildren(...report.facts.map(drawFact));
  byId("causes").replaceChildren(...report.causes.map(drawCause));
  byId("checks").replaceChildren(
    ...report.causes.map((cause) => makeElement("li", "", cause.next_check))
  );
}

async function showExample() {
  const response = await fetch("/static/example_report.json");
  drawReport(await response.json(), true);
}

// ---------- Analysing ----------

async function analyse(startId = null) {
  showError("");
  showState("loading");
  byId("analyse").disabled = true;
  byId("analyse").textContent = "Analysing incident";

  const clues = { start_id: startId };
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
byId("incident-form").addEventListener("submit", (event) => {
  event.preventDefault(); // Stop the browser from reloading the page.
  analyse();
});
byId("start").addEventListener("change", () => analyse(byId("start").value));
byId("show-example").addEventListener("click", showExample);
loadSamples();
