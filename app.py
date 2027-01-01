"""TracePilot: the Flask app that joins every part of the project together."""

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from checker import build_report, clean_causes, count_copied_lines
from llm import CHATBOT_QUESTION, AIError, ask_chatbot, challenge, suggest
from search import search_web
from secrets_filter import hide_secrets
from timeline import build_timeline

# Read the .env file, so the keys are available through os.getenv().
load_dotenv()

app = Flask(__name__)

INCIDENTS_FOLDER = Path(__file__).parent / "incidents"
INPUT_FIELDS = ("alerts", "logs", "changes")
MAX_CHARACTERS = 20_000  # The limit for each box.

# The AI's ideas for each set of clues are saved here. Changing the start time is then instant,
# and an earlier report can still be shown if the AI is busy.
SAVED_IDEAS = Path(__file__).parent / "saved_ideas.json"


def is_configured(name):
    """Return True if a setting has a real value, not a blank or a placeholder."""
    value = os.getenv(name, "").strip()
    return bool(value) and not value.startswith("your_")


def get_status():
    """Say which services are ready. Never return the keys themselves."""
    return {
        "ai": all(is_configured(n) for n in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")),
        "search": is_configured("TAVILY_API_KEY"),
    }


def load_incidents():
    """Read every sample incident in the incidents folder."""
    incidents = []
    for path in sorted(INCIDENTS_FOLDER.glob("*.json")):
        incident = json.loads(path.read_text(encoding="utf-8"))
        incident["id"] = path.stem  # "incident1.json" becomes "incident1"
        incidents.append(incident)
    return incidents


def find_input_error(data):
    """Return a message if the engineer's input can't be used, or None if it's fine."""
    if not isinstance(data, dict):
        return "The request must be JSON with alerts, logs and changes."
    for field in INPUT_FIELDS:
        text = data.get(field, "")
        if not isinstance(text, str):
            return f"The {field} must be text."
        if len(text) > MAX_CHARACTERS:
            return f"The {field} are too long. Keep them under {MAX_CHARACTERS:,} characters."
    if not data.get("logs", "").strip():
        return "Add at least one log line, so there is evidence to check."
    return None


def read_saved_ideas():
    """Read the saved ideas. A missing or broken file counts as empty."""
    try:
        saved = json.loads(SAVED_IDEAS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def fingerprint(clues):
    """Return a code for the clues. The same clues always give the same one."""
    return hashlib.sha256(json.dumps(clues, sort_keys=True).encode()).hexdigest()


def save_ideas(key, value):
    """Save one AI answer with the time and the service it came from, next to the earlier ones."""
    saved = read_saved_ideas()
    service = urlparse(os.getenv("LLM_BASE_URL", "")).hostname or "not recorded"
    saved[key] = {**value, "service": service, "saved_at": datetime.now().strftime("%d %b, %H:%M")}
    # Write a new file first, then swap it in, so stopping halfway can't damage the earlier reports.
    new_file = SAVED_IDEAS.with_name(f"{SAVED_IDEAS.name}.{os.getpid()}.tmp")
    try:
        new_file.write_text(json.dumps(saved, indent=2), encoding="utf-8")
        new_file.replace(SAVED_IDEAS)
    except OSError as error:
        # The answer can still be shown. It just won't be remembered.
        print("The answer couldn't be saved:", type(error).__name__)


def get_ideas(clues, timeline, ask_again=False):
    """Search the web, then ask the AI to suggest causes and challenge them."""
    key = fingerprint(clues)
    saved = read_saved_ideas()
    if key in saved and not ask_again:
        return saved[key]

    # Search for the event where the trouble started.
    start = next((e for e in timeline["events"] if e["id"] == timeline["start_id"]), None)
    ideas = {"web": search_web(start), "suggestion": None, "objections": None, "ai_message": "", "saved_at": ""}
    try:
        ideas["suggestion"] = suggest(clues, ideas["web"]["links"])
        causes = clean_causes(ideas["suggestion"])
        ideas["objections"] = challenge(clues, causes) if causes else {}
    except AIError as error:
        # Show the reason instead of an unchallenged or made-up diagnosis.
        return {**ideas, "suggestion": None, "ai_message": str(error)}
    save_ideas(key, ideas)
    return ideas


@app.route("/")
def home():
    """Show the dashboard."""
    return render_template("index.html")


@app.route("/health")
def health():
    """Return a small JSON reply, to check that the server is running."""
    return jsonify({"app": "ok", **get_status()})


@app.route("/incidents")
def incidents():
    """Send the sample incidents to the page."""
    return jsonify(load_incidents())


@app.route("/analyze", methods=["POST"])
def analyze():
    """Check the clues, hide secrets and return the report."""
    data = request.get_json(silent=True)
    error = find_input_error(data)
    if error:
        return jsonify({"error": error}), 400
    # Hide secrets first, so nothing after this line ever sees them.
    clues = {field: hide_secrets(data.get(field, "")) for field in INPUT_FIELDS}
    timeline = build_timeline(clues, data.get("start_id"))
    ideas = get_ideas(clues, timeline, ask_again=data.get("ask_again") is True)

    report = {"timeline": timeline, "web": ideas["web"], "ai_message": ideas["ai_message"], "saved_at": ideas["saved_at"]}
    if ideas["suggestion"] is not None:
        # The AI had its say. From here on, Python decides.
        report.update(build_report(ideas["suggestion"], ideas["objections"], timeline, ideas["web"]["links"]))
    return jsonify(report)


@app.route("/chatbot", methods=["POST"])
def chatbot():
    """Ask a plain chatbot about the same clues, to compare its answer with TracePilot's."""
    data = request.get_json(silent=True)
    error = find_input_error(data)
    if error:
        return jsonify({"error": error}), 400
    clues = {field: hide_secrets(data.get(field, "")) for field in INPUT_FIELDS}
    key = "chatbot-" + fingerprint(clues)
    answer = read_saved_ideas().get(key)
    if answer is None or data.get("ask_again") is True:
        try:
            answer = {"text": ask_chatbot(clues), "saved_at": ""}
        except AIError as problem:
            return jsonify({"error": str(problem)}), 502
        save_ideas(key, answer)
    timeline = build_timeline(clues)
    copied = count_copied_lines(answer["text"], timeline["events"] + timeline["untimed"])
    return jsonify({**answer, "question": CHATBOT_QUESTION, "copied_lines": copied})


if __name__ == "__main__":
    # Debug mode reloads the app when you save a file. Use it only on your own computer.
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
