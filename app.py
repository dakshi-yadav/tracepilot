"""TracePilot: the Flask app that joins every part of the project together."""

import json
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

from search import search_web
from secrets_filter import hide_secrets
from timeline import build_timeline

# Read the .env file, so the keys are available through os.getenv().
load_dotenv()

app = Flask(__name__)

INCIDENTS_FOLDER = Path(__file__).parent / "incidents"
INPUT_FIELDS = ("alerts", "logs", "changes")
MAX_CHARACTERS = 20_000  # The limit for each box.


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

    # Search the web for the event where the trouble started.
    start = next((e for e in timeline["events"] if e["id"] == timeline["start_id"]), None)
    return jsonify({"timeline": timeline, "web": search_web(start)})


if __name__ == "__main__":
    # Debug mode reloads the app when you save a file. Use it only on your own computer.
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
