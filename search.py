"""Search the web with Tavily for problems like this one.

Web pages describe other people's systems. They can hint at a cause,
but they are never proof of what happened on the engineer's own system.
"""

import os
import re
from urllib.parse import urlparse

import tavily
from tavily import TavilyClient

MAX_LINKS = 5
MAX_QUERY = 300      # Characters. Short, focused searches work best.
TIMEOUT_SECONDS = 10

# Remember earlier searches while the app runs, so repeats don't use up credits.
_cache = {}


def make_query(event):
    """Turn a log event into a search, such as 'database connection pool full'."""
    text = event["text"]
    text = re.sub(r"\b(ERROR|FATAL|CRITICAL|WARN|WARNING|ALERT|INFO)\b:?", " ", text)
    text = re.sub(r"\b[\w-]+=\S+", " ", text)         # order=1044 means nothing to other people
    text = text.replace("[hidden email]", " ").replace("[hidden]", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:MAX_QUERY]


def name_kind(url):
    """Say what kind of page a link looks like, judging only by its address."""
    address = urlparse(url)
    host, path = (address.hostname or "").lower(), address.path.lower()
    if host.startswith("status.") or host.endswith(".statuspage.io"):
        return "Status page"
    if host in ("github.com", "gitlab.com") and "/issues/" in path:
        return "Reported issue"
    if "/releases" in path or "changelog" in path or "release-notes" in path:
        return "Release notes"
    if host.startswith("docs.") or "/docs/" in path or "/documentation/" in path:
        return "Documentation"
    return "Web page"


def explain_failure(error):
    """Turn a Tavily error into a message the engineer can act on."""
    if isinstance(error, tavily.InvalidAPIKeyError):
        return "Tavily didn't accept the key. Check TAVILY_API_KEY in .env, then restart the app."
    if isinstance(error, tavily.UsageLimitExceededError):
        return "Tavily's usage limit has been reached, so there are no web results."
    return "Tavily couldn't be reached, so there are no web results. The rest of the report still works."


def search_web(event):
    """Search for one event. Always returns a result, even if the search fails."""
    result = {"query": "", "links": [], "message": ""}
    key = os.getenv("TAVILY_API_KEY", "").strip()

    if event is None:
        return {**result, "message": "There is no error or alert to search for."}
    if not key or key.startswith("your_"):
        return {**result, "message": "Web search is off. Add TAVILY_API_KEY to .env to turn it on."}

    query = make_query(event)
    if not query:
        return {**result, "message": "The error has no words to search for."}
    if query in _cache:
        return _cache[query]
    result["query"] = query

    try:
        reply = TavilyClient(api_key=key).search(
            query=query,
            search_depth="basic",  # 1 credit. "advanced" costs 2.
            max_results=MAX_LINKS,
            timeout=TIMEOUT_SECONDS,
        )
        for page in reply.get("results", []):
            url = page.get("url") or ""
            if not url.startswith(("https://", "http://")):
                continue  # Never show a link that could run code, such as javascript:
            result["links"].append({
                "title": page.get("title") or url,
                "url": url,
                "kind": name_kind(url),
                "snippet": (page.get("content") or "")[:300],
            })
    except Exception as error:  # A failed search must never stop the investigation.
        # Print only the error's name, because its text could contain private details.
        print("Tavily search failed:", type(error).__name__)
        return {**result, "links": [], "message": explain_failure(error)}

    if not result["links"]:
        result["message"] = "Tavily found no matching pages."
    _cache[query] = result
    return result
