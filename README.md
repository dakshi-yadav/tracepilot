# TracePilot

**Evidence-first incident diagnosis for on-call engineers.**

*Know what happened. Understand what might have happened. Verify before acting.*

Built for **Hack the New Year 2027** (Team LGTM), Challenge 1: **Midnight Deploy** (On-Call and Incident Response).

> **Status:** in development during the hackathon (30 December 2026 to 1 January 2027). This README describes the planned design. Tick off the items under [Progress](#progress) as they start working.

## The problem

It is 11:50 PM on New Year's Eve. The website breaks and the alerts will not stop. One tired engineer has to find the cause from messy alerts, logs and recent changes.

It is easy to blame the wrong thing, and a tool that gives a confident wrong answer can make the outage longer.

## The solution

The engineer pastes in the alerts, logs and recent changes. TracePilot shows what happened first, separates confirmed facts from possible causes, and suggests safe next steps. When there is not enough evidence, it says so.

## Features

| Feature | What it does |
| --- | --- |
| **Incident Log** | Puts logs, changes and alerts on one timeline, so you can see what happened first |
| **Proof Check** | The main report: confirmed facts, possible causes and safe next steps |
| **Evidence Passport** | Opens when you click a cause. Shows what supports it, what goes against it and what is missing |
| **Chatbot vs TracePilot** | Gives the same incident to a plain AI prompt and to TracePilot, and shows both answers (planned for the final) |

## Example

| Time | Event |
| --- | --- |
| 11:35 PM | Everything is normal |
| 11:40 PM | Database errors begin |
| 11:48 PM | New code goes live |
| 11:50 PM | Payments fail and the alert fires |

The obvious suspect is the new code. But the errors began 8 minutes before it went live, so TracePilot marks it **"Ruled out as the starting cause"**. It may still have made things worse, so TracePilot does not call it harmless.

The database being full stays a **possible cause** until the engineer checks it.

## How it works

```
Alerts + logs + recent changes
        |
Python reads the times ----------> Incident Log
        |
Tavily searches for known bugs, docs and outages
        |
Nebius suggests possible causes
        |
Nebius looks for evidence against each cause
        |
Python checks every quote and sets the labels
        |
One JSON result
        |--> Proof Check
        |--> Evidence Passport
```

### What the AI can and cannot decide

| Decided by the AI | Decided by Python code |
| --- | --- |
| Possible causes | Whether a quote really exists in the input |
| Which evidence supports or contradicts a cause | Whether the times rule a cause out |
| What is missing | The evidence label and its reason |
| Suggested next checks | The order of events in the Incident Log |

The AI cannot mark its own guess as a fact.

### Evidence labels

| Label | Rule |
| --- | --- |
| **Strongly supported** | 2 or more verified clues from different sources, and nothing against it |
| **Partially supported** | 2 or more verified clues, but from one source or with something against it |
| **Weakly supported** | Only 1 verified clue |
| **Unknown** | No verified clues |
| **Ruled out as the starting cause** | The times show it happened after the problem began |

"Different sources" means, for example, one log line and one deployment record. Two copies of the same error count as one clue.

TracePilot does not show percentages such as "95% sure", because it has no reliable way to measure them.

### Design decisions

- **Finding the start:** the incident starts at the first error line. The engineer can change it.
- **Ruling out a cause:** each cause must quote the event it blames, so Python can compare the times.
- **Facts:** a fact is shown as the exact line from the input, never reworded by the AI.
- **Web results:** they never change a label. They only move a cause higher among causes with the same label.
- **Secrets:** they are hidden before anything is sent to Nebius or Tavily.

## How we use Nebius

Nebius Token Factory runs the AI model. It is used in two steps:

1. **Suggest:** read the incident and list facts and possible causes as JSON.
2. **Challenge:** look for evidence that each suggested cause is wrong.

> **Note:** while our Nebius credits are pending, development may use another OpenAI-compatible provider. Switching to Nebius only needs new values in `.env`. Remove this note once Nebius is connected.

## How we use Tavily

Tavily searches the live web for the error message and finds:

- known bugs and GitHub issues
- official documentation and release notes
- outage reports from outside providers

Web results can support a possible cause, but they never become a confirmed fact about the engineer's own system. Only the engineer's own alerts, logs and changes can do that.

## Technology

- **Backend:** Python, Flask
- **Frontend:** HTML, CSS, JavaScript
- **AI:** Nebius Token Factory (OpenAI-compatible API)
- **Search:** Tavily Search API
- **Data format:** JSON
- **Version control:** Git and GitHub

## Project structure

```
tracepilot/
├── incidents/            made-up test incidents
│   ├── incident1.json
│   ├── incident2.json
│   └── incident3.json
├── templates/
│   └── index.html        the web page
├── static/
│   ├── style.css         the page's styles
│   ├── app.js            page logic: samples, sending clues, drawing the report
│   ├── example_report.json   hand-written example, not a real analysis
│   └── fonts/            Archivo and IBM Plex Mono (open licence)
├── app.py                Flask app that joins everything
├── llm.py                talks to the AI model
├── search.py             talks to Tavily
├── checker.py            checks quotes and times, sets labels
├── timeline.py           reads the times and puts events in order
├── secrets_filter.py     hides passwords, keys and emails
├── test_timeline.py      automatic tests for Module 2
├── test_search.py        automatic tests for Module 3
├── requirements.txt
├── .env.example          settings template, safe to commit
├── .env                  your real API keys (never commit this)
├── .gitignore
└── README.md
```

## Setup

**1. Create the environment (Windows)**

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

On macOS or Linux, activate it with `source venv/bin/activate`.

**2. Create a `.env` file**

Run `copy .env.example .env` (Windows), then fill in your values:

```
LLM_BASE_URL=https://api.tokenfactory.nebius.com/v1/
LLM_API_KEY=your_key_here
LLM_MODEL=your_model_name_here
TAVILY_API_KEY=your_key_here
FLASK_DEBUG=1
```

If you are using OpenRouter for now, set `LLM_BASE_URL=https://openrouter.ai/api/v1`.

**3. Keep secrets and packages out of GitHub**

Add these lines to `.gitignore`:

```
.env
venv/
__pycache__/
```

**4. Run the app**

```
python app.py
```

Then open http://127.0.0.1:5000 in your browser.

## Data formats

### Input

```json
{
  "title": "Wrong suspect: payments fail after a release",
  "alerts": ["2026-12-31T23:50:00 ALERT Payments failing"],
  "logs": ["2026-12-31T23:40:12 ERROR database connection pool full"],
  "changes": ["2026-12-31T23:48:00 Deployed checkout-service v2.4.1"]
}
```

This is the format of each sample file in `incidents/`. The page sends the same three fields to `/analyze`, each as one block of text with one event per line.

Always store the full date. Otherwise 00:05 is sorted before 23:50.

### Output of `/analyze`

```json
{
  "timeline": {
    "start_id": "logs-7",
    "events": [
      {
        "id": "logs-7",
        "source": "logs",
        "line": 7,
        "time": "2026-12-31T23:40:12",
        "type": "error",
        "text": "ERROR database connection pool full",
        "quote": "2026-12-31T23:40:12 ERROR database connection pool full"
      }
    ],
    "untimed": []
  },
  "facts": [
    {
      "text": "The database reported full connections at 23:40",
      "quote": "2026-12-31T23:40 ERROR database connections full",
      "verified": true
    }
  ],
  "causes": [
    {
      "text": "Full database connections are stopping payments",
      "label": "Weakly supported",
      "label_reason": "Only 1 verified clue",
      "evidence_for": [
        {
          "quote": "2026-12-31T23:40 ERROR database connections full",
          "source": "logs",
          "verified": true
        }
      ],
      "evidence_against": [],
      "missing": ["Number of open connections"],
      "next_check": "Count open database connections"
    }
  ],
  "web": {
    "query": "database connection pool full",
    "links": [{"title": "...", "url": "...", "kind": "Reported issue", "snippet": "..."}],
    "message": ""
  }
}
```

Only Python sets `timeline`, `verified`, `label` and `label_reason`. So far, `/analyze` returns `timeline` and `web`. `web` holds the `query`, the `links` and a `message` if there are none.

## Test incidents

All data is made up.

| Incident | What happens | What TracePilot should do |
| --- | --- | --- |
| **1. Wrong suspect** | New code is blamed, but the errors started earlier | Rule it out as the starting cause |
| **2. Outside problem** | A provider outage or known bug | Use a real, public bug, find it through Tavily and move that cause up |
| **3. Not enough proof** | Important logs are missing | Say it cannot tell yet, and list what is missing |

## Safety

- Every suggested check should be low-risk and should only look, not change anything.
- TracePilot never fixes or changes a system by itself.
- Passwords, emails and keys should be removed from logs before they are sent to the AI or Tavily.
- If Tavily fails, the app should still work without web links.
- If the AI returns broken JSON, the app tries once more and then shows an error.

## Known limits

- It depends on the clues it is given. Missing logs mean weaker answers.
- A verified quote proves the line is in the logs, not that the cause is correct.
- Comparing times only works if the clocks on different systems agree.
- It has only been designed for made-up incidents so far.

## Implementation log

### Module 0: setup

- **Implemented:** a Flask server with a homepage and a `/health` route. Both show whether the settings were found, never the keys.
- **Files:** `app.py`, `templates/index.html`, `static/style.css`, `requirements.txt`, `.env.example`, `.gitignore`
- **How it works:** `load_dotenv()` reads `.env`, Flask matches the address to a function, and that function returns a page or JSON.
- **Test:** run `python app.py`, then open http://127.0.0.1:5000 and http://127.0.0.1:5000/health
- **Known limits:** it checks that a key is present, not that it works.

### Module 1: dashboard

- **Implemented:** the input form, sample selector, loading and error states, input checks, and the report layout.
- **Files:** `templates/index.html`, `static/style.css`, `static/app.js`, `static/example_report.json`, `incidents/incident1.json`, `app.py`
- **How it works:** `app.js` gets the samples from `/incidents` and sends the clues to `/analyze`. Flask checks them and replies with JSON. A solid line on the page means proven, and a dashed line means possible.
- **Test:** choose the sample and click **Analyse incident**. Then clear the logs and try again. Click **Show an example report** to see the layout.
- **Known limits:** the page needs JavaScript. The example report is written by hand.

### Module 2: incident timeline

- **Implemented:** hiding secrets, reading times, sorting events, finding the first error, and showing how long before or after it each change happened.
- **Files:** `timeline.py`, `secrets_filter.py`, `test_timeline.py`, `app.py`, `templates/index.html`, `static/app.js`, `static/style.css`
- **How it works:** Flask hides secrets, then `build_timeline()` reads each line's time, names its type and sorts everything. No AI is used. The engineer can choose a different starting event, and can click an event to find its line.
- **Test:** run `python -m unittest`, then analyse the sample incident.
- **Known limits:** each line must start with a full date and time. Times without a time zone are treated as UTC. The secret filter catches common shapes only, so it can miss some.

### Module 3: Tavily web search

- **Implemented:** searching the web for the event where the trouble started, naming the kind of each page, and clear messages when the search fails.
- **Files:** `search.py`, `test_search.py`, `app.py`, `templates/index.html`, `static/app.js`, `static/style.css`
- **How it works:** `make_query()` removes the log level and private values from the error. `search_web()` sends the rest to Tavily and keeps up to 5 links. Repeated searches are remembered while the app runs.
- **Test:** run `python -m unittest` (no key needed). Then add `TAVILY_API_KEY` to `.env`, restart the app and analyse the sample.
- **Known limits:** the kind of page is judged only by its address. Each new search uses 1 Tavily credit. Tavily receives the cleaned error text, so check that it holds nothing private.

## Progress

**For the elimination round (31 December, 4:30 PM)**

- [ ] Incident 1 works from start to finish
- [ ] Quotes and times are checked by code
- [ ] Tavily results appear and affect the answer
- [ ] Proof Check shows facts, causes and next steps
- [ ] Evidence Passport opens on click
- [x] Incident Log timeline
- [ ] Incidents 2 and 3 work
- [ ] Backup demo video

**For the final submission (1 January, 12:30 PM)**

- [ ] Nebius connected
- [ ] Chatbot vs TracePilot page, using saved results from real runs
- [ ] Results table from testing 5 to 6 incidents
- [ ] Live deployment link
- [ ] Final presentation

## Team

| Role | Owns | Name |
| --- | --- | --- |
| AI | `llm.py`, prompts | |
| Backend | `app.py`, `checker.py`, merging on GitHub | |
| Search and data | `search.py`, `incidents/` | |
| Page and pitch | `index.html`, demo, documentation | |

## Links

- **GitHub repository:** add link
- **Live demo:** add link
- **Demo video (optional):** add link
