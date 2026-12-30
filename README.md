# AI readiness CLI

Check, from your terminal or CI, how ready a web page is for AI search and AI assistants like ChatGPT, Claude and Perplexity. One command gives a score out of 100 and the fixes that matter most.

Example output, shortened:

```
$ ai-readiness https://example.com

AI readiness for https://example.com/
Score: 72/100 (grade C)

 ✓ Page loads                        10/10  HTTP 200 from https://example.com/
 ✓ HTTPS                               5/5  Served over HTTPS.
 ✓ Can be indexed                    10/10  No noindex on the page.
 ✓ robots.txt                          5/5  Found, with 2 rule groups and 0 AI crawlers named.
 ✓ AI search crawlers allowed        15/15  OAI-SearchBot, Claude-SearchBot and PerplexityBot may read this page.
 ✓ Assistants can open the page      10/10  ChatGPT, Claude and Perplexity can open the page when a person asks about it.
 i Model training crawlers                  Training crawlers are allowed.
 ✓ XML sitemap                         5/5  Found at https://example.com/sitemap.xml
 ! llms.txt                           0/10  No llms.txt.
 ...
Fix first:
 1. Add JSON-LD with Organization (or Person or LocalBusiness) and WebSite.
 2. Add /llms.txt: a short Markdown guide to your key pages for AI assistants (llmstxt.org).
```

No dependencies: it needs only Python 3.9 or newer.

## What it checks

| Check | Points | Why it matters |
|---|---|---|
| Page loads with HTTP 200 | 10 | Crawlers drop pages that error. |
| HTTPS | 5 | Basic trust signal. |
| No `noindex` (meta tag or `X-Robots-Tag` header) | 10 | A noindexed page can't be cited. |
| robots.txt exists and answers cleanly | 5 | An erroring robots.txt can keep crawlers away. |
| AI search crawlers allowed (OAI-SearchBot, Claude-SearchBot, PerplexityBot) | 15 | Blocked here means absent from those AI search answers. |
| User-request crawlers allowed (ChatGPT-User, Claude-User, Perplexity-User) | 10 | Assistants need these to open the page when someone asks about it. |
| Model training crawlers (GPTBot, ClaudeBot, Google-Extended, Applebot-Extended, CCBot) | info | Reported, not scored: blocking training is a valid choice and doesn't affect AI search. |
| XML sitemap, linked from robots.txt | 5 | Helps crawlers find every page. |
| `/llms.txt` in the [llms.txt format](https://llmstxt.org/) | 10 | A plain guide to your key pages for AI assistants. |
| Title, meta description, canonical, Open Graph, `lang`, one `h1` | 21 | The basics every engine reads. |
| JSON-LD structured data with Organization, LocalBusiness or Person, and WebSite | 12 | Tells assistants who runs the site. |
| Text readable without JavaScript (150+ words) | 10 | Most AI crawlers don't run JavaScript, so client-rendered content is invisible to them. |

robots.txt is read the way crawlers read it (RFC 9309): a crawler with its own group ignores the `*` group, and the longest matching rule wins.

## Install

```bash
pipx install git+https://github.com/tanveerjafri/ai-readiness-cli.git
```

Or run it without installing:

```bash
git clone https://github.com/tanveerjafri/ai-readiness-cli.git
cd ai-readiness-cli
python3 -m ai_readiness https://example.com
```

## Use

```bash
ai-readiness https://example.com                     # one page
ai-readiness https://example.com https://example.com/pricing/   # several pages
ai-readiness https://example.com --json              # JSON for reports and dashboards
ai-readiness https://example.com --min-score 80      # exit code 1 below 80, for CI
```

### In GitHub Actions

Fail a deploy check when the score drops:

```yaml
name: AI readiness
on:
  schedule:
    - cron: "0 6 * * 1"
  workflow_dispatch:
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install git+https://github.com/tanveerjafri/ai-readiness-cli.git
      - run: ai-readiness https://example.com --min-score 80
```

## Limits

- It checks the HTML the server sends, like an AI crawler does. It does not run JavaScript.
- It reads robots.txt rules for the page you give it, not for every page.
- A high score means the page is easy for AI assistants to read and understand. It can't promise they will cite it.

## Develop

```bash
python3 -m unittest discover -s tests -t .
```

## Related

- [AI Search SEO](https://github.com/tanveerjafri/wp-ai-search-seo): a WordPress plugin that fixes most of these checks for you.
- [AI Crawler Log](https://github.com/tanveerjafri/wp-ai-crawler-log): see which pages AI crawlers actually read on a WordPress site.

## License

MIT. See [LICENSE](LICENSE).

## Author

Built by [Tanveer Jafri](https://tanveerjafri.com), WordPress developer and SEO specialist. Want this fixed on your site? [Get in touch](https://tanveerjafri.com/contact/).
