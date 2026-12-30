"""TracePilot: the Flask app that joins every part of the project together."""

import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template

# Read the .env file, so the keys are available through os.getenv().
load_dotenv()

app = Flask(__name__)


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


@app.route("/")
def home():
    """Show the homepage."""
    return render_template("index.html", status=get_status())


@app.route("/health")
def health():
    """Return a small JSON reply, to check that the server is running."""
    return jsonify({"app": "ok", **get_status()})


if __name__ == "__main__":
    # Debug mode reloads the app when you save a file. Use it only on your own computer.
    app.run(debug=os.getenv("FLASK_DEBUG") == "1")
