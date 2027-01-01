"""Proof Check: decide what is proven and how well each cause is supported.

The AI only offers ideas. Every decision in this file is made with plain Python rules.
"""

import re

MAX_CAUSES = 4
SHORTEST_QUOTE = 12  # A shorter quote, such as "ERROR", would match almost anything.

STRONG, PARTIAL, WEAK, UNKNOWN = "Strongly supported", "Partially supported", "Weakly supported", "Unknown"
RULED_OUT = "Ruled out as the starting cause"
LABEL_ORDER = [STRONG, PARTIAL, WEAK, UNKNOWN, RULED_OUT]

# A check must only look. These first words mean it would change something.
RISKY_START = re.compile(
    r"^(restart|reboot|delete|drop|remove|kill|stop|roll\s?back|revert|undo|disable|enable|increase|decrease|"
    r"change|update|deploy|redeploy|scale|flush|clear|reset|truncate|set|modify|turn|switch|patch|install|upgrade|move)\b",
    re.IGNORECASE,
)


# ---------- Reading the AI's answer safely ----------

def as_text(value):
    """Return clean text, whatever the AI sent."""
    return re.sub(r"\s+", " ", value).strip() if isinstance(value, str) else ""


def as_list(value):
    return value if isinstance(value, list) else []


def as_texts(value):
    """Return the useful text items from a list, without repeats."""
    return list(dict.fromkeys(text for text in map(as_text, as_list(value)) if text))


# ---------- Checking the evidence ----------

def find_line(quote, lines):
    """Find the engineer's line that contains this quote. Return None if there isn't one."""
    quote = as_text(quote)
    if len(quote) < SHORTEST_QUOTE:
        return None
    for line in lines:
        if quote in as_text(line["quote"]):
            return line
    return None


def check_quote(quote, lines, reason=""):
    """Label one quote as verified or not. A verified quote shows the engineer's own line."""
    line = find_line(quote, lines)
    if line is None:
        evidence = {"quote": as_text(quote), "verified": False}
    else:
        evidence = {"quote": line["quote"], "source": line["source"], "line": line["line"], "verified": True}
    return {**evidence, "reason": reason} if reason else evidence


def check_quotes(quotes, lines):
    """Check a list of quotes and drop exact repeats."""
    checked = {}
    for quote, reason in quotes:
        if as_text(quote):
            evidence = check_quote(quote, lines, reason)
            checked.setdefault(evidence["quote"], evidence)
    return list(checked.values())


def count_clues(evidence, lines):
    """Count the different verified clues, and note which sources and types they have.

    The same error seen five times is one clue, so times and numbers are ignored.
    An alert says that something is wrong but not why, so it doesn't support any one cause.
    """
    line_by_quote = {line["quote"]: line for line in lines}
    clues, sources, types = set(), set(), set()
    for item in evidence:
        if item["verified"] and item["source"] != "alerts":
            line = line_by_quote[item["quote"]]
            clues.add((item["source"], re.sub(r"\d+", "#", line["text"])))
            sources.add(item["source"])
            types.add(line.get("type", "normal"))
    return len(clues), sorted(sources), types


def count_copied_lines(answer, lines):
    """Count the engineer's lines that a chatbot's answer repeats word for word. The time may be left out."""
    answer = as_text(answer)
    texts = {as_text(line["text"]) for line in lines}
    return sum(len(text) >= SHORTEST_QUOTE and text in answer for text in texts)


# ---------- Choosing the label ----------

def choose_label(blamed, start, evidence_for, evidence_against, lines):
    """Return the label and the reason for it."""
    # Errors, warnings and alerts are symptoms. Only a change or a normal event can be "too late" to be the cause.
    could_be_cause = blamed is not None and blamed.get("type") in ("change", "normal")
    if start and could_be_cause and blamed["time"] > start["time"]:
        return RULED_OUT, (
            f"It happened at {blamed['time'][11:]}, after the trouble started at {start['time'][11:]}. "
            "It may still have made things worse."
        )

    clues, sources, types = count_clues(evidence_for, lines)
    against = any(item["verified"] for item in evidence_against)
    if clues == 0:
        return UNKNOWN, "No verified clues support it."
    if clues == 1:
        return WEAK, "Only 1 verified clue supports it" + (", and there is evidence against it." if against else ".")
    if types == {"normal"}:
        return WEAK, "Only routine events support it. No error, warning or change points to it."
    if against:
        return PARTIAL, f"{clues} verified clues support it, but there is evidence against it."
    if len(sources) == 1:
        return PARTIAL, f"{clues} verified clues support it, but they all come from the {sources[0]}."
    return STRONG, f"{clues} verified clues from the changes and the logs support it, and nothing was found against it."


def make_safe_check(text):
    """Keep a check only if it looks at things without changing them."""
    text = as_text(text)
    if any(RISKY_START.match(sentence) for sentence in re.split(r"(?<=[.;])\s+", text)):
        return "The AI suggested a step that could change your system, so it is hidden."
    return text


# ---------- Building the report ----------

def clean_causes(suggestion):
    """Keep only the causes that have text, up to the limit."""
    causes = [cause for cause in as_list(suggestion.get("causes")) if isinstance(cause, dict) and as_text(cause.get("text"))]
    return [{**cause, "text": as_text(cause["text"])} for cause in causes[:MAX_CAUSES]]


def check_cause(cause, objection, lines, start, links):
    """Check one cause and give it a label."""
    evidence_for = check_quotes([(quote, "") for quote in as_list(cause.get("evidence_for"))], lines)
    evidence_against = check_quotes(
        [(item.get("quote"), as_text(item.get("reason"))) for item in as_list(objection.get("evidence_against")) if isinstance(item, dict)],
        lines,
    )
    blamed = find_line(cause.get("blamed_event"), lines)
    if blamed is not None and "time" not in blamed:
        blamed = None  # Without a time, it can't be compared.

    label, reason = choose_label(blamed, start, evidence_for, evidence_against, lines)
    pages = [n for n in as_list(cause.get("web_pages")) if type(n) is int and 1 <= n <= len(links)]
    return {
        "text": cause["text"],
        "label": label,
        "label_reason": reason,
        "blamed_event": blamed["quote"] if blamed else "",
        "evidence_for": evidence_for,
        "evidence_against": evidence_against,
        "weak_points": as_texts(objection.get("weak_points")),
        "missing": as_texts(as_list(cause.get("missing")) + as_list(objection.get("missing"))),
        "next_check": make_safe_check(cause.get("next_check")),
        "web": [links[n - 1] for n in dict.fromkeys(pages)],
    }


def make_verdict(causes):
    """Sum up the report in one honest sentence."""
    best = causes[0] if causes else None
    if best and best["label"] in (STRONG, PARTIAL):
        return f"Check this first: {best['text']}"
    return "We can't tell yet. There isn't enough evidence to point to one cause."


def build_report(suggestion, objections, timeline, links):
    """Turn the AI's ideas into a checked report."""
    lines = timeline["events"] + timeline["untimed"]
    start = next((event for event in timeline["events"] if event["id"] == timeline["start_id"]), None)

    # A fact is always the engineer's own line, never the AI's wording.
    found = [find_line(quote, lines) for quote in as_list(suggestion.get("facts"))]
    facts = {line["id"]: line for line in [start, *found] if line is not None}
    ordered = sorted(facts.values(), key=lambda line: line.get("time", "9"))

    by_number = {item.get("cause_number"): item for item in as_list(objections.get("challenges"))
                 if isinstance(item, dict) and type(item.get("cause_number")) is int}
    causes = [check_cause(cause, by_number.get(number, {}), lines, start, links)
              for number, cause in enumerate(clean_causes(suggestion), start=1)]
    # Best supported first. Web pages only decide the order between causes with the same label.
    causes.sort(key=lambda cause: (LABEL_ORDER.index(cause["label"]), not cause["web"]))

    return {
        "facts": [{"quote": line["quote"], "source": line["source"], "line": line["line"], "verified": True} for line in ordered],
        "causes": causes,
        "verdict": make_verdict(causes),
    }
