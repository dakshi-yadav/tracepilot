"""Run every sample incident and write what really happened to RESULTS.md.

python measure.py          uses saved reports where there are any
python measure.py --fresh  asks the AI again for every incident

If the AI is busy, run "python measure.py" again later. It only asks for what is missing.
"""

import re
import sys
from datetime import datetime
from pathlib import Path

import app
from checker import RULED_OUT

RESULTS = Path(__file__).parent / "RESULTS.md"

# What a good answer looks like, written down before the runs. "words" must appear in the top cause.
# None means that the right answer is "we can't tell yet".
EXPECTED = {
    "incident1": {"answer": "The moved report job came first, and the release is ruled out", "words": r"report|job", "ruled_out": "Deployed checkout-service"},
    "incident2": {"answer": "Old software on our side doesn't accept the certificate chain", "words": r"openssl|root ca|dst root"},
    "incident3": {"answer": "Say that it can't tell yet", "words": None},
    "incident4": {"answer": "The new release uses a column that isn't there", "words": r"price_band|column|3\.2\.0|release|deploy"},
    "incident5": {"answer": "The database login expired at midnight", "words": r"expire|expiry|expiration"},
}


def judge(report, expected):
    """Compare the report with the expected answer. This is a simple word match, so a person must check it too."""
    causes, unsure = report["causes"], report["verdict"].startswith("We can't tell")
    if expected["words"] is None:
        return unsure
    if unsure or not re.search(expected["words"], causes[0]["text"], re.IGNORECASE):
        return False
    blamed = expected.get("ruled_out")
    return not blamed or any(blamed in cause["blamed_event"] and cause["label"] == RULED_OUT for cause in causes)


def count_quotes(report):
    """Return how many of the AI's quotes are real, and how many it gave."""
    quotes = [item["verified"] for cause in report["causes"] for item in cause["evidence_for"] + cause["evidence_against"]]
    return sum(quotes), len(quotes)


def run(incident, client, fresh):
    """Get TracePilot's report and the chatbot's answer for one incident."""
    clues = {field: "\n".join(incident[field]) for field in app.INPUT_FIELDS}
    report = client.post("/analyze", json={**clues, "ask_again": fresh}).get_json()
    chatbot = client.post("/chatbot", json={**clues, "ask_again": fresh}).get_json()
    key = app.fingerprint({field: app.hide_secrets(text) for field, text in clues.items()})
    saved = app.read_saved_ideas().get(key, {})
    return report, chatbot, saved


def clean(text):
    """Keep text on one line, so it can't break the table."""
    return re.sub(r"\s+", " ", str(text)).replace("|", "/")


def write_results(rows):
    """Turn the runs into a Markdown page."""
    done = [row for row in rows if "causes" in row["report"]]
    passed = sum(judge(row["report"], row["expected"]) for row in done)
    real, total = (sum(numbers) for numbers in zip(*(count_quotes(row["report"]) for row in done))) if done else (0, 0)
    lines = [
        "# Test results", "",
        f"Written by `measure.py` on {datetime.now():%d %b %Y, %H:%M}. Each incident was judged on one run.", "",
        f"- **Finished:** {len(done)} of {len(rows)} incidents",
        f"- **Matched the expected answer:** {passed} of {len(done)}",
        f"- **AI quotes that are really in the clues:** {real} of {total}", "",
        "| Incident | Expected answer | TracePilot's answer | Label of the top cause | Match | Real quotes | AI service | Run |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        report, saved = row["report"], row["saved"]
        if "causes" not in report:
            why = report.get("ai_message") or report.get("error")
            lines.append(f"| {clean(row['title'])} | {row['expected']['answer']} | Not finished: {clean(why)} | | | | | |")
            continue
        real, total = count_quotes(report)
        cells = [row["title"], row["expected"]["answer"], report["verdict"], report["causes"][0]["label"] if report["causes"] else "",
                 "Yes" if judge(report, row["expected"]) else "No", f"{real} of {total}", saved.get("service", "not recorded"), saved.get("saved_at", "")]
        lines.append("| " + " | ".join(map(clean, cells)) + " |")
    lines += [
        "", "**How to read this:** these are made-up incidents that we wrote ourselves, so the numbers are small and don't prove accuracy on real systems. "
        "\"Match\" is a word check by `measure.py`. Read each answer to confirm it.", "",
        "## The chatbot's answers", "", "The same clues, with one plain question. Nothing was checked by code, so a person must judge these.", "",
    ]
    for row in rows:
        text = row["chatbot"].get("text") or f"Not finished: {row['chatbot'].get('error')}"
        lines += [f"### {clean(row['title'])}", "", *("> " + line for line in text.splitlines()), ""]
    RESULTS.write_text("\n".join(lines), encoding="utf-8")
    return len(done)


def main(fresh=False):
    client, rows = app.app.test_client(), []
    incidents = [incident for incident in app.load_incidents() if incident["id"] in EXPECTED]
    for number, incident in enumerate(incidents, start=1):
        print(f"\n{number} of {len(incidents)}: {incident['title']}")
        report, chatbot, saved = run(incident, client, fresh)
        print("  ", report.get("verdict") or report.get("ai_message"))
        rows.append({"title": incident["title"], "expected": EXPECTED[incident["id"]], "report": report, "chatbot": chatbot, "saved": saved})
        done = write_results(rows)  # Write after every incident, so stopping early loses nothing.
    print(f"\n{done} of {len(rows)} finished. Open RESULTS.md to read them.")


if __name__ == "__main__":
    main(fresh="--fresh" in sys.argv)
