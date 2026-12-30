"""The checks, their weights and the score."""

from __future__ import annotations

import gzip
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass

from . import __version__, page, robots

USER_AGENT = f"ai-readiness-cli/{__version__} (+https://github.com/tanveerjafri/ai-readiness-cli)"

# Crawler token, company, purpose.
AI_CRAWLERS = [
    ("OAI-SearchBot", "OpenAI", "search"),
    ("ChatGPT-User", "OpenAI", "user"),
    ("GPTBot", "OpenAI", "training"),
    ("Claude-SearchBot", "Anthropic", "search"),
    ("Claude-User", "Anthropic", "user"),
    ("ClaudeBot", "Anthropic", "training"),
    ("PerplexityBot", "Perplexity", "search"),
    ("Perplexity-User", "Perplexity", "user"),
    ("Google-Extended", "Google", "training"),
    ("Applebot-Extended", "Apple", "training"),
    ("CCBot", "Common Crawl", "training"),
]


@dataclass
class Result:
    id: str
    title: str
    status: str  # pass, warn, fail, info
    points: int
    max_points: int
    detail: str
    fix: str = ""


@dataclass
class Response:
    url: str
    status: int
    headers: dict
    text: str
    error: str = ""


def fetch(url: str, timeout: float = 15.0, user_agent: str = USER_AGENT, max_bytes: int = 5_000_000) -> Response:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept-Encoding": "gzip", "Accept": "*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(max_bytes)
            if r.headers.get("Content-Encoding", "").lower() == "gzip":
                raw = gzip.decompress(raw)
            charset = r.headers.get_content_charset() or "utf-8"
            return Response(r.geturl(), r.status, {k.lower(): v for k, v in r.headers.items()}, raw.decode(charset, "replace"))
    except urllib.error.HTTPError as e:
        body = e.read(200_000).decode("utf-8", "replace") if e.fp else ""
        return Response(url, e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, body)
    except (urllib.error.URLError, OSError, ValueError) as e:
        return Response(url, 0, {}, "", str(getattr(e, "reason", e)))


def normalize(url: str) -> str:
    if "://" not in url:
        url = "https://" + url
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path or "/", parts.query, ""))


def run(url: str, timeout: float = 15.0, fetcher=fetch) -> dict:
    url = normalize(url)
    origin = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(url))
    results: list[Result] = []
    add = results.append

    home = fetcher(url, timeout)
    if home.status != 200:
        reason = home.error or f"HTTP {home.status}"
        add(Result("reachable", "Page loads", "fail", 0, 10, f"The page did not load ({reason}).", "Make sure the page answers with HTTP 200 to crawlers."))
        return _summary(url, results)
    add(Result("reachable", "Page loads", "pass", 10, 10, f"HTTP 200 from {home.url}"))

    https = home.url.startswith("https://")
    add(Result("https", "HTTPS", "pass" if https else "fail", 5 if https else 0, 5,
               "Served over HTTPS." if https else "Served over plain HTTP.",
               "" if https else "Redirect every page to HTTPS."))

    doc = page.read(home.text)
    x_robots = home.headers.get("x-robots-tag", "").lower()
    meta_robots = doc.meta.get("robots", "").lower()
    noindex = "noindex" in x_robots or "noindex" in meta_robots
    add(Result("indexable", "Can be indexed", "fail" if noindex else "pass", 0 if noindex else 10, 10,
               "The page asks search engines not to index it (noindex)." if noindex else "No noindex on the page.",
               "Remove noindex from the meta robots tag or X-Robots-Tag header." if noindex else ""))

    # robots.txt
    rob = fetcher(origin + "/robots.txt", timeout)
    groups, sitemaps = ([], [])
    if rob.status == 200:
        groups, sitemaps = robots.parse(rob.text)
    path = urllib.parse.urlsplit(url).path or "/"
    blocked = {"search": [], "user": [], "training": []}
    named = 0
    for agent, _company, purpose in AI_CRAWLERS:
        if not robots.is_allowed(groups, agent, path):
            blocked[purpose].append(agent)
        if robots.has_named_group(groups, agent):
            named += 1
    if rob.status == 200:
        add(Result("robots", "robots.txt", "pass", 5, 5, f"Found, with {len(groups)} rule groups and {named} AI crawlers named."))
    elif rob.status == 404:
        add(Result("robots", "robots.txt", "warn", 3, 5, "No robots.txt, so every crawler is allowed by default.",
                   "Add a robots.txt that names the AI crawlers you allow and links your sitemap."))
    else:
        add(Result("robots", "robots.txt", "warn", 0, 5, f"robots.txt answered {rob.error or 'HTTP ' + str(rob.status)}.",
                   "A robots.txt that errors can make crawlers stay away. Serve it with HTTP 200 or 404."))

    s_blocked = blocked["search"]
    add(Result("ai_search", "AI search crawlers allowed", "fail" if s_blocked else "pass", 0 if s_blocked else 15, 15,
               f"Blocked: {', '.join(s_blocked)}." if s_blocked else "OAI-SearchBot, Claude-SearchBot and PerplexityBot may read this page.",
               "Allow these crawlers in robots.txt, or the site can't appear in their AI search answers." if s_blocked else ""))
    u_blocked = blocked["user"]
    add(Result("ai_user", "Assistants can open the page", "warn" if u_blocked else "pass", 0 if u_blocked else 10, 10,
               f"Blocked: {', '.join(u_blocked)}." if u_blocked else "ChatGPT, Claude and Perplexity can open the page when a person asks about it.",
               "Allow these user-request crawlers, or assistants can't read the page for someone who asks." if u_blocked else ""))
    t_blocked = blocked["training"]
    add(Result("ai_training", "Model training crawlers", "info", 0, 0,
               f"Blocked: {', '.join(t_blocked)}." if t_blocked else "Training crawlers are allowed.",
               "This is your choice. Blocking training does not affect AI search."))

    # Sitemap
    sitemap_url = sitemaps[0] if sitemaps else origin + "/sitemap.xml"
    sm = fetcher(sitemap_url, timeout)
    sm_ok = sm.status == 200 and ("<urlset" in sm.text or "<sitemapindex" in sm.text)
    if not sm_ok and not sitemaps:
        alt = fetcher(origin + "/wp-sitemap.xml", timeout)
        if alt.status == 200 and ("<urlset" in alt.text or "<sitemapindex" in alt.text):
            sm_ok, sitemap_url = True, origin + "/wp-sitemap.xml"
    add(Result("sitemap", "XML sitemap", "pass" if sm_ok else "warn", (5 if sitemaps else 3) if sm_ok else 0, 5,
               f"Found at {sitemap_url}" + ("" if sitemaps else ", but robots.txt doesn't link it.") if sm_ok else "No XML sitemap found.",
               "" if sm_ok and sitemaps else ("Add a Sitemap: line to robots.txt." if sm_ok else "Publish an XML sitemap and link it from robots.txt.")))

    # llms.txt
    llms = fetcher(origin + "/llms.txt", timeout)
    text = llms.text.strip() if llms.status == 200 else ""
    is_html = text[:200].lower().lstrip().startswith(("<!doctype", "<html"))
    if text and not is_html:
        has_h1 = text.startswith("# ")
        has_summary = any(line.startswith("> ") for line in text.splitlines()[:10])
        links = text.count("](")
        good = has_h1 and links >= 3
        problems = [p for p, ok in (("no '# Title' first line", has_h1), ("no '> summary' line", has_summary), ("fewer than 3 links", links >= 3)) if not ok]
        add(Result("llms", "llms.txt", "pass" if good and has_summary else "warn", 10 if good and has_summary else 6, 10,
                   f"Found, with {links} links." + (f" Missing: {'; '.join(problems)}." if problems else ""),
                   "" if not problems else "Follow the llms.txt format: a # title, a > summary and a list of your key pages as Markdown links."))
    else:
        add(Result("llms", "llms.txt", "warn", 0, 10, "No llms.txt.",
                   "Add /llms.txt: a short Markdown guide to your key pages for AI assistants (llmstxt.org)."))

    # On-page basics
    title_len = len(doc.title)
    add(Result("title", "Title", "pass" if 10 <= title_len <= 70 else "warn", (5 if 10 <= title_len <= 70 else 2) if title_len else 0, 5,
               f'"{doc.title}" ({title_len} characters)' if title_len else "No <title>.",
               "" if 10 <= title_len <= 70 else "Write a clear title of 10 to 70 characters."))
    desc = doc.meta.get("description", "").strip()
    add(Result("description", "Meta description", "pass" if 50 <= len(desc) <= 170 else "warn", (5 if 50 <= len(desc) <= 170 else 2) if desc else 0, 5,
               f"{len(desc)} characters." if desc else "No meta description.",
               "" if 50 <= len(desc) <= 170 else "Write a 50 to 160 character description of what the page offers."))
    add(Result("canonical", "Canonical link", "pass" if doc.canonical else "warn", 3 if doc.canonical else 0, 3,
               doc.canonical or "No canonical link.", "" if doc.canonical else "Add <link rel=\"canonical\"> pointing to the preferred URL."))
    og = [k for k in ("og:title", "og:description", "og:image") if doc.meta.get(k)]
    add(Result("social", "Open Graph tags", "pass" if len(og) == 3 else "warn", len(og), 3,
               f"Has {', '.join(og) or 'none'}.", "" if len(og) == 3 else "Add og:title, og:description and og:image."))
    add(Result("lang", "Language", "pass" if doc.lang else "warn", 2 if doc.lang else 0, 2,
               f'lang="{doc.lang}"' if doc.lang else "No lang attribute on <html>.", "" if doc.lang else "Add lang to the <html> tag."))
    add(Result("h1", "Main heading", "pass" if doc.h1 == 1 else "warn", 3 if doc.h1 else 0, 3,
               f"{doc.h1} <h1> tags.", "" if doc.h1 == 1 else "Use exactly one <h1> that says what the page is about."))

    # Structured data
    types, broken = page.schema_types(doc.json_ld)
    who = types & {"Organization", "Person", "LocalBusiness", "Corporation", "ProfessionalService", "Store", "OnlineStore"}
    if doc.json_ld:
        pts = 5 + (5 if who else 0) + (2 if "WebSite" in types else 0)
        add(Result("schema", "Structured data", "pass" if who and not broken else "warn", pts if not broken else 2, 12,
                   f"Types: {', '.join(sorted(types)) or 'none'}." + (f" {broken} block(s) are not valid JSON." if broken else ""),
                   "" if who and not broken else ("Fix the invalid JSON-LD." if broken else "Add Organization, LocalBusiness or Person schema so assistants know who runs the site.")))
    else:
        add(Result("schema", "Structured data", "fail", 0, 12, "No JSON-LD structured data.",
                   "Add JSON-LD with Organization (or Person or LocalBusiness) and WebSite."))

    # Content without JavaScript
    words = doc.words
    add(Result("content", "Text without JavaScript", "pass" if words >= 150 else ("warn" if words >= 50 else "fail"),
               10 if words >= 150 else (5 if words >= 50 else 0), 10,
               f"About {words} words readable without running JavaScript.",
               "" if words >= 150 else "Most AI crawlers don't run JavaScript. Render the main content in the HTML (server-side)."))

    return _summary(url, results)


def _summary(url: str, results: list[Result]) -> dict:
    got = sum(r.points for r in results)
    total = sum(r.max_points for r in results) or 1
    # A page that does not load scores 0 out of the full total.
    if results and results[0].id == "reachable" and results[0].status == "fail":
        total = 100
    score = round(100 * got / total)
    grade = "A" if score >= 90 else "B" if score >= 75 else "C" if score >= 60 else "D" if score >= 40 else "F"
    return {"url": url, "score": score, "grade": grade, "checks": [asdict(r) for r in results]}
