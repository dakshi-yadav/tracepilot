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
  // On a phone, the clues fold away while the report is open.
  document.body.classList.toggle("clues-folded", name !== "empty");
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
  item.append(drawQuote(fact));
  return item;
}

// A verified quote is a button that finds the line in the clues. An unverified one is plain text.
function drawQuote(evidence) {
  if (!evidence.verified) {
    const box = makeElement("div", "quote not-found");
    box.append(makeElement("code", "", evidence.quote));
    box.append(makeElement("span", "source", "✗ Not found in your clues, so it doesn't count"));
    return box;
  }
  const button = makeElement("button", "quote");
  button.type = "button";
  button.append(makeElement("code", "", evidence.quote));
  const place = evidence.line ? `${evidence.source}, line ${evidence.line}` : evidence.source;
  button.append(makeElement("span", "source", `✓ Found in your ${place}`));
  if (evidence.reason) button.append(makeElement("span", "reason", evidence.reason));
  if (evidence.line) button.addEventListener("click", () => findInClues(evidence));
  return button;
}

// One part of the passport: a heading, then its items, or a plain note if there are none.
function drawPart(title, items, emptyText) {
  const part = makeElement("section");
  part.append(makeElement("h4", "", title));
  if (!items.length) {
    part.append(makeElement("p", "", emptyText));
    return part;
  }
  const list = makeElement("ul");
  for (const child of items) {
    const item = makeElement("li");
    item.append(child);
    list.append(item);
  }
  part.append(list);
  return part;
}

// A label is always a symbol, words and a colour, so nobody has to rely on colour alone.
const SYMBOLS = { Strongly: "✓", Partially: "", Weakly: "○", Unknown: "?", Ruled: "✕" };

function fillTag(tag, label) {
  const kind = label.split(" ")[0];
  const symbol = makeElement("span", "", SYMBOLS[kind] || "");
  symbol.setAttribute("aria-hidden", "true");
  tag.className = `tag ${kind.toLowerCase()}`;
  tag.replaceChildren(symbol, label);
  return tag;
}

function drawPassport(cause) {
  const text = (words) => makeElement("p", "", words);
  const passport = makeElement("div", "passport");
  passport.append(
    drawPart("What supports it", (cause.evidence_for || []).map(drawQuote), "Nothing in your clues."),
    drawPart("What goes against it", (cause.evidence_against || []).map(drawQuote), "Nothing found."),
    drawPart("What is missing", (cause.missing || []).map(text), "Nothing was listed.")
  );
  if (cause.weak_points?.length) passport.append(drawPart("Doubts raised by the AI, not proven", cause.weak_points.map(text)));
  if (cause.web?.length) passport.append(drawPart("Similar cases on the web", cause.web.map(drawLinkTitle)));
  if (cause.next_check) passport.append(drawPart("Check next", [text(cause.next_check)]));
  return passport;
}

function drawCause(cause) {
  const ruledOut = cause.label.startsWith("Ruled out");
  const item = makeElement("li", ruledOut ? "ruled-out" : "possible");
  // <details> opens and closes by itself, and works with the keyboard too.
  const details = makeElement("details");
  const summary = makeElement("summary");
  summary.append(makeElement("h3", "", cause.text));
  summary.append(fillTag(makeElement("strong"), cause.label));
  summary.append(makeElement("p", "", cause.label_reason));
  details.append(summary, drawPassport(cause));
  item.append(details);
  return item;
}

// Select one line in an input box and scroll to it.
function findInClues(event) {
  document.body.classList.remove("clues-folded");
  const box = byId(event.source);
  const lines = box.value.split("\n");
  const from = lines.slice(0, event.line - 1).join("\n").length + (event.line > 1 ? 1 : 0);
  box.focus();
  box.setSelectionRange(from, from + (lines[event.line - 1] || "").length);
  box.scrollIntoView({ block: "nearest" });
  box.scrollTop = (event.line - 3) * parseFloat(getComputedStyle(box).lineHeight);
  box.scrollLeft = 0;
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

function drawLinkTitle(link) {
  const title = makeElement("a", "", link.title);
  title.href = link.url;
  title.target = "_blank";
  title.rel = "noopener noreferrer";
  return title;
}

function drawLink(link) {
  const item = makeElement("li", "possible");
  item.append(drawLinkTitle(link));
  item.append(makeElement("span", "kind", `${link.kind} on ${new URL(link.url).hostname}`));
  item.append(makeElement("p", "", link.snippet));
  return item;
}

function drawWeb(web) {
  byId("web-query").textContent = web.query ? `Searched for: ${web.query}` : "";
  byId("web-message").textContent = web.message;
  byId("links").replaceChildren(...web.links.map(drawLink));
}

// The report has three tabs, and one is open at a time.
const TABS = ["diagnosis", "timeline", "web", "chatbot"];

function openTab(name) {
  for (const tab of TABS) {
    byId(`tab-${tab}`).setAttribute("aria-selected", tab === name);
    byId(`${tab}-section`).hidden = tab !== name;
  }
}

// The card at the top: the answer, how well it is supported, and the first thing to check.
function drawAnswer(report) {
  const causes = report.causes || [];
  const found = causes.length > 0 && /^(Strongly|Partially)/.test(causes[0].label);
  const check = causes.map((cause) => cause.next_check).find((text) => text && !text.startsWith("The AI suggested a step"));
  byId("answer").classList.toggle("found", found);
  byId("answer-label").hidden = !found;
  if (found) fillTag(byId("answer-label"), causes[0].label);
  byId("answer-check").hidden = !check;
  byId("answer-check").textContent = check ? `Look here next: ${check}` : "";
}

// Draw only the parts that the report contains.
function drawReport(report, isExample, keepTab = false) {
  byId("example-note").hidden = !isExample;
  // Show a tab only if the report has that part.
  byId("tab-timeline").hidden = !report.timeline;
  byId("tab-web").hidden = !report.web;
  byId("tab-chatbot").hidden = isExample || !report.causes;
  if (isExample || !keepTab) openTab("diagnosis");
  byId("diagnosis").hidden = !report.causes;
  byId("ai-message").hidden = !report.ai_message;
  byId("ai-message").textContent = report.ai_message || "";
  byId("verdict").textContent = report.verdict || "There is no diagnosis this time";
  drawAnswer(report);
  byId("saved").hidden = !report.saved_at;
  byId("saved-text").textContent = `The AI's ideas were saved on ${report.saved_at}.`;
  if (report.timeline) drawTimeline(report.timeline);
  if (report.web) drawWeb(report.web);
  if (report.causes) drawDiagnosis(report);
  showState("report");
}

// ---------- Chatbot vs TracePilot ----------

let shown = null; // The report and the exact clues behind it, so both answers use the same clues.

function resetComparison() {
  byId("comparison").hidden = true;
  byId("chatbot-progress").hidden = true;
  byId("chatbot-message").textContent = "";
  byId("ask-chatbot").hidden = false;
}

// Count the different lines that TracePilot quotes and Python found in the clues.
function countVerified(report) {
  const quotes = [...report.facts, ...report.causes.flatMap((cause) => [...cause.evidence_for, ...cause.evidence_against])];
  return new Set(quotes.filter((item) => item.verified).map((item) => item.quote)).size;
}

function drawComparison(chatbot, report) {
  // Remove the ** and # marks that chatbots use for bold text and headings.
  byId("chatbot-answer").textContent = chatbot.text.replace(/\*\*|^#+ /gm, "");
  byId("chatbot-question").textContent = chatbot.question;
  byId("chatbot-saved").textContent = chatbot.saved_at ? `The chatbot's answer was saved on ${chatbot.saved_at}.` : "";
  byId("our-verdict").textContent = report.verdict;
  byId("our-causes").replaceChildren(...report.causes.map((cause) => {
    const item = makeElement("li", "", cause.text);
    item.append(fillTag(makeElement("strong"), cause.label));
    return item;
  }));
  const rows = [
    ["Exact lines from your clues", chatbot.copied_lines, `${countVerified(report)}, each checked by code`],
    ["Label set by fixed rules", "No", "Yes, for every cause"],
    ["Times compared by code", "No", "Yes"],
  ];
  byId("comparison-rows").replaceChildren(...rows.map(([name, ...values]) => {
    const row = makeElement("tr");
    const head = makeElement("th", "", name);
    head.scope = "row";
    row.append(head, ...values.map((value) => makeElement("td", "", String(value))));
    return row;
  }));
  byId("comparison").hidden = false;
}

async function askChatbot(askAgain = false) {
  const asked = shown;
  resetComparison();
  byId("ask-chatbot").hidden = true;
  byId("chatbot-progress").hidden = false;
  byId("chatbot-message").textContent = "Asking the chatbot. This can take a minute.";
  let message = "";
  let answer = null;
  try {
    const response = await fetch("/chatbot", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...asked.clues, ask_again: askAgain }),
    });
    answer = await response.json();
    if (!response.ok) [message, answer] = [answer.error, null];
  } catch {
    message = "The server didn't answer properly. Check that python app.py is running, then try again.";
    answer = null;
  }
  if (asked !== shown) return; // A newer report is on the page now.
  byId("chatbot-progress").hidden = true;
  byId("chatbot-message").textContent = message;
  if (answer) drawComparison(answer, asked.report);
  else byId("ask-chatbot").hidden = false;
}

function drawDiagnosis(report) {
  byId("facts").replaceChildren(...report.facts.map(drawFact));
  byId("causes").replaceChildren(...report.causes.map(drawCause));
  byId("checks").replaceChildren(
    ...report.causes.filter((cause) => cause.next_check).map((cause) => makeElement("li", "", cause.next_check))
  );
}

async function showExample() {
  const response = await fetch("/static/example_report.json");
  drawReport(await response.json(), true);
}

// ---------- Analysing ----------

async function analyse(startId = null, askAgain = false) {
  showError("");
  showState("loading");
  byId("analyse").disabled = true;
  byId("analyse").textContent = "Analysing incident";

  const clues = { start_id: startId, ask_again: askAgain };
  for (const field of FIELDS) clues[field] = byId(field).value;

  try {
    const response = await fetch("/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(clues),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error);
    shown = { report: result, clues };
    resetComparison();
    drawReport(result, false, Boolean(startId) && !askAgain);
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
for (const tab of TABS) byId(`tab-${tab}`).addEventListener("click", () => {
  openTab(tab);
  // On a phone the tabs are at the bottom, so start reading the new tab from its top.
  if (matchMedia("(max-width: 860px)").matches) byId(`${tab}-section`).scrollIntoView();
});
byId("show-clues").addEventListener("click", () => {
  document.body.classList.remove("clues-folded");
  scrollTo(0, 0);
});
byId("ask-chatbot").addEventListener("click", () => askChatbot());
byId("chatbot-again").addEventListener("click", () => askChatbot(true));
byId("ask-again").addEventListener("click", () => analyse(byId("start").value, true));
byId("show-example").addEventListener("click", showExample);
loadSamples();
