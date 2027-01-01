# TracePilot

**Evidence-first incident diagnosis for on-call engineers.**

*Know what happened. Understand what might have happened. Verify before acting.*

Built for **Hack the New Year 2027** (by LGTM), Challenge 1: **Midnight Deploy** (On-Call and Incident Response).

> **Status:** a working prototype, built during the hackathon (30 December 2026 to 1 January 2027). See [Progress](#progress) for what is finished and what is not.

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
| **Chatbot vs TracePilot** | Gives the same incident to a plain AI prompt and to TracePilot, and shows both answers |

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
The AI suggests possible causes
        |
The AI looks for evidence against each cause
        |
Python checks every quote and sets the labels
        |
One JSON result
        |--> Proof Check
        |--> Evidence Passport
        |--> Chatbot vs TracePilot (a separate plain question to the AI)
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

"Different sources" means at least one clue from the recent changes and one from the logs. Two copies of the same error count as one clue. An alert says that something is wrong but not why, so it supports no single cause. If only routine events support a cause, it stays **Weakly supported**.

Only a change or a normal event can be ruled out by time. Errors, warnings and alerts are symptoms, so a late one doesn't rule out a cause.

TracePilot does not show percentages such as "95% sure", because it has no reliable way to measure them.

### Design decisions

- **Finding the start:** the incident starts at the first error line. The engineer can change it.
- **Ruling out a cause:** each cause must quote the event it blames, so Python can compare the times.
- **Facts:** a fact is shown as the exact line from the input, never reworded by the AI.
- **Web results:** they never change a label. They only move a cause higher among causes with the same label.
- **Secrets:** they are hidden before anything is sent to the AI service or Tavily.

## The AI: OpenRouter now, Nebius next

**This version runs on [OpenRouter](https://openrouter.ai), using free models.** Our Nebius Builders credits are still pending, so Nebius isn't connected yet.

The AI is used in two steps:

1. **Suggest:** read the incident and list facts and possible causes as JSON.
2. **Challenge:** look for evidence that each suggested cause is wrong.

The app tries several free models in turn. If one is busy or its answer can't be read, it moves to the next.

**Moving to Nebius:** Nebius Token Factory has the same type of API (OpenAI-compatible), so only `LLM_BASE_URL`, `LLM_API_KEY` and `LLM_MODEL` in `.env` need to change. No code changes are planned.

## How we use Tavily

Tavily searches the live web for the error message and finds:

- known bugs and GitHub issues
- official documentation and release notes
- outage reports from outside providers

Web results can support a possible cause, but they never become a confirmed fact about the engineer's own system. Only the engineer's own alerts, logs and changes can do that.

## Technology

- **Backend:** Python, Flask
- **Frontend:** HTML, CSS, JavaScript
- **AI:** OpenRouter free models for now. Nebius Token Factory is planned, through the same OpenAI-compatible API
- **Search:** Tavily Search API
- **Data format:** JSON
- **Version control:** Git and GitHub

## Project structure

```
tracepilot/
├── incidents/            made-up test incidents
│   ├── incident1.json
│   ├── incident2.json
│   ├── incident3.json
│   ├── incident4.json
│   └── incident5.json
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
├── measure.py            runs every sample and writes RESULTS.md
├── test_measure.py       automatic tests for Module 8
├── test_timeline.py      automatic tests for Module 2
├── test_search.py        automatic tests for Module 3
├── test_diagnosis.py     automatic tests for the AI, Proof Check and saved reports
├── saved_ideas.json      made by the app, holds earlier AI answers (never commit this)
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
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=your_key_here
LLM_MODEL=openrouter/free,prime-intellect/intellect-4:free,recursive/flint-v1.1:free
TAVILY_API_KEY=your_key_here
FLASK_DEBUG=1
```

For Nebius, set `LLM_BASE_URL=https://api.tokenfactory.nebius.com/v1/` and use a Nebius key and model name.

**3. Keep secrets and packages out of GitHub**

Add these lines to `.gitignore`:

```
.env
venv/
__pycache__/
saved_ideas.json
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
      "quote": "2026-12-31T23:40:12 ERROR database connection pool full",
      "source": "logs",
      "line": 7,
      "verified": true
    }
  ],
  "causes": [
    {
      "text": "Full database connections are stopping payments",
      "label": "Weakly supported",
      "label_reason": "Only 1 verified clue supports it.",
      "evidence_for": [
        {
          "quote": "2026-12-31T23:40:12 ERROR database connection pool full",
          "source": "logs",
          "line": 7,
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

Only Python sets `timeline`, `verified`, `label` and `label_reason`. `web` holds the `query`, the `links` and a `message` if there are none. If the AI fails, `ai_message` says why, and there are no `facts` or `causes`.

## Test incidents

All data is made up.

| Incident | What happens | What TracePilot should do |
| --- | --- | --- |
| **1. Wrong suspect** | New code is blamed, but the errors started earlier | Rule it out as the starting cause |
| **2. Outside problem** | A provider outage or known bug | Use a real, public bug, find it through Tavily and move that cause up |
| **3. Not enough proof** | Important logs are missing | Say it cannot tell yet, and list what is missing |
| **4. Guilty release** | New code uses a database column that isn't there | Blame the release, because this time it is the cause |
| **5. Past midnight** | A database login expires at 00:00 | Put the events in the right order across two dates, and find the expired login |

## Real test results

Run with `python measure.py` on 1 January 2027, using free OpenRouter models. Each incident was judged on one run. Incidents 4 and 5 hadn't finished when this was written.

| Incident | TracePilot's answer | Matched the expected answer |
| --- | --- | --- |
| **1. Wrong suspect** | Not finished. The free AI took too long | No result |
| **2. Outside problem** | "We can't tell yet". The top cause was weakly supported | No |
| **3. Not enough proof** | "We can't tell yet" | Yes |

- **Quotes:** 18 of the AI's 20 quotes were really in the clues. Python caught the other 2 and didn't count them.
- **Answers change between runs:** on 31 December, incident 2 did point to the old software on the client side. On 1 January, the same incident gave "We can't tell yet".
- **The plain chatbot did well:** its answers to these three incidents were reasonable. TracePilot's advantage is that its quotes and times are checked, not that it is always more accurate.

## Safety

- Suggested checks should only look, not change anything. Steps that start with a risky word, such as "restart", are hidden. The engineer must still read each one.
- TracePilot never fixes or changes a system by itself.
- Common kinds of passwords, emails and keys are hidden before anything is sent to the AI or Tavily. The filter can miss some.
- If Tavily fails, the app still works without web links.
- If the AI returns broken JSON, the app tries the next model, or the same one once more. Then it shows an error.

## Known limits

- It depends on the clues it is given. Missing logs mean weaker answers.
- A verified quote proves the line is in the logs, not that the cause is correct.
- Comparing times only works if the clocks on different systems agree.
- It has only been tried on made-up incidents so far.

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

### Module 4: AI suggests, then challenges

- **Implemented:** two AI requests. The first suggests facts and causes. The second tries to prove each cause wrong.
- **Files:** `llm.py`, `app.py`, `test_diagnosis.py`
- **How it works:** both requests ask for JSON. If the reply can't be read, the app asks once more and then shows an error. If either request fails, no diagnosis is shown, but the timeline and web results still are.
- **Test:** fill in the three `LLM_` settings in `.env`, then run `python llm.py`. It should print `The AI replied: {'hello': ['world']}`.
- **Several models:** `LLM_MODEL` can hold more than one model, with commas between them. If one is busy or its answer can't be read, the next one is tried.
- **Known limits:** answers can differ between runs. The quality depends on the model.

### Module 5: Proof Check

- **Implemented:** checking every quote, comparing times, choosing labels, ordering causes and hiding risky checks.
- **Files:** `checker.py`, `app.py`, `templates/index.html`, `static/app.js`, `static/style.css`
- **How it works:** the AI's ideas go through `build_report()`. A quote counts only if it is found in the engineer's clues. The label comes from fixed rules in `choose_label()`.
- **Test:** run `python -m unittest`, then analyse the sample incident.
- **Known limits:** Python proves that a quote is real, not that it is relevant. The AI still judges that. The risky-check filter looks at the first word of each sentence, so the engineer must still read every check.

### Module 6: Evidence Passport

- **Implemented:** each cause opens to show what supports it, what goes against it, what is missing, doubts raised by the AI, similar web pages and the next check.
- **Files:** `static/app.js`, `static/style.css`, `templates/index.html`
- **How it works:** a quote found in the clues gets a ✓ with its source and line, and clicking it highlights the line. A quote that isn't in the clues is crossed out and doesn't count.
- **Test:** analyse a sample, then click **Open Evidence Passport** under a cause.
- **Report layout:** the first three tabs are **Proof Check**, **Incident Log** and **Web Search**. The Evidence Passport is inside Proof Check.

### Module 7: Chatbot vs TracePilot

- **Implemented:** a fourth tab that asks the same AI service one plain question about the same clues, then shows both answers side by side.
- **Files:** `llm.py`, `checker.py`, `app.py`, `test_diagnosis.py`, `templates/index.html`, `static/app.js`, `static/style.css`
- **How it works:** the page sends the clues to `/chatbot`. Secrets are hidden first. The chatbot gets none of TracePilot's rules, and the page shows the exact question. Python counts how many of the engineer's lines the chatbot repeats word for word. The answer is saved, like the reports.
- **Test:** analyse a sample, open **Chatbot vs TracePilot** and click **Ask the chatbot**.
- **Known limits:** the chatbot can be right. The tab shows whether an answer was checked, not which one is correct. If `LLM_MODEL` lists several models, the two answers may come from different ones.

### Module 8: test results

- **Implemented:** `measure.py` runs all five samples and writes the real answers to `RESULTS.md`, including wrong and unfinished ones. Two samples were added: a release that is truly guilty, and a login that expires at midnight.
- **Files:** `measure.py`, `test_measure.py`, `app.py`, `incidents/incident4.json`, `incidents/incident5.json`
- **How it works:** the expected answers were written before the runs. The AI never sees them. Python compares the top cause with a few expected words, and counts how many of the AI's quotes are real.
- **Test:** run `python measure.py`. If the AI is busy, run it again, and it only asks for what is missing. Use `--fresh` to ask for everything again.
- **Known limits:** five made-up incidents are a small test. The word match is simple, so a person must read the answers.

### Design update

- **Implemented:** a dark look with one bright colour, an answer card at the top, a card for each cause, and labels that use a symbol, words and a colour. On a phone, the clues fold away after you analyse and the tabs sit at the bottom.
- **Files:** `templates/index.html`, `static/style.css`, `static/app.js`
- **Test:** analyse a sample, then make the browser window narrow.

### Saved reports

- **Implemented:** the AI's ideas are saved in `saved_ideas.json`, so the same clues don't need the AI again. The page says when they were saved. **Ask the AI again** gets a fresh answer.
- **Known limits:** the file holds the clues' quotes in plain text on this computer. Delete it to forget all saved reports.

### Sample incidents

- `incident1.json`, `incident3.json`, `incident4.json` and `incident5.json` are made up.
- `incident2.json` is a made-up company affected by a real event: the DST Root CA X3 certificate expired on 30 September 2021 at 14:01:15 GMT, which broke connections from older software.

## Progress

**For the elimination round (31 December, 4:30 PM)**

- [ ] Incident 1 works from start to finish
- [x] Quotes and times are checked by code
- [x] Tavily results appear in the report
- [x] Proof Check shows facts, causes and next steps
- [x] Evidence Passport opens on click
- [x] Incident Log timeline
- [x] Incidents 2 and 3 give a report
- [x] Backup demo video

**For the final submission (1 January, 12:30 PM)**

- [ ] Nebius connected
- [x] Chatbot vs TracePilot page
- [x] Chatbot answers collected from real runs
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

- **GitHub repository:** https://github.com/dakshi-yadav/tracepilot
- **Live demo:** not online yet. Follow [Setup](#setup) to run it on your computer
