import unittest

from ai_readiness.checks import Response, run

GOOD_HTML = """<!doctype html><html lang="en"><head>
<title>Acme Plumbing | Emergency plumbers in Leeds</title>
<meta name="description" content="Emergency plumbers in Leeds, available 24 hours a day for leaks, boilers and blocked drains.">
<link rel="canonical" href="https://acme.example/">
<meta property="og:title" content="Acme"><meta property="og:description" content="x"><meta property="og:image" content="https://acme.example/a.jpg">
<script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"LocalBusiness","name":"Acme"},{"@type":"WebSite","url":"https://acme.example/"}]}</script>
</head><body><h1>Emergency plumbers in Leeds</h1><p>""" + ("word " * 200) + """</p><script>var hidden = "not counted";</script></body></html>"""

LLMS = "# Acme\n\n> Emergency plumbers in Leeds.\n\n## Pages\n\n- [Home](https://acme.example/)\n- [Boilers](https://acme.example/boilers/)\n- [Contact](https://acme.example/contact/)\n"


def fake_site(pages):
    def fetcher(url, timeout=15.0):
        if url in pages:
            status, text, headers = pages[url]
            return Response(url, status, headers, text)
        return Response(url, 404, {}, "not found")
    return fetcher


class ChecksTest(unittest.TestCase):
    def test_good_site_scores_high(self):
        site = fake_site({
            "https://acme.example/": (200, GOOD_HTML, {}),
            "https://acme.example/robots.txt": (200, "User-agent: *\nDisallow: /wp-admin/\nUser-agent: GPTBot\nDisallow: /\nSitemap: https://acme.example/sitemap.xml\n", {}),
            "https://acme.example/sitemap.xml": (200, "<urlset></urlset>", {}),
            "https://acme.example/llms.txt": (200, LLMS, {}),
        })
        report = run("acme.example", fetcher=site)
        by_id = {c["id"]: c for c in report["checks"]}
        self.assertEqual(report["score"], 100)
        self.assertEqual(by_id["ai_training"]["detail"], "Blocked: GPTBot.")
        self.assertEqual(by_id["content"]["status"], "pass")

    def test_blocked_and_bare_site(self):
        site = fake_site({
            "https://bare.example/": (200, "<html><body><div id=app></div><script>render()</script></body></html>", {"x-robots-tag": "noindex"}),
            "https://bare.example/robots.txt": (200, "User-agent: *\nDisallow: /\n", {}),
        })
        report = run("https://bare.example", fetcher=site)
        by_id = {c["id"]: c for c in report["checks"]}
        self.assertLess(report["score"], 40)
        self.assertEqual(by_id["indexable"]["status"], "fail")
        self.assertEqual(by_id["ai_search"]["status"], "fail")
        self.assertEqual(by_id["content"]["status"], "fail")
        self.assertEqual(by_id["llms"]["status"], "warn")

    def test_unreachable(self):
        report = run("https://down.example", fetcher=lambda url, timeout=15.0: Response(url, 0, {}, "", "connection refused"))
        self.assertEqual(report["score"], 0)
        self.assertEqual(report["grade"], "F")

    def test_html_llms_is_not_llms(self):
        site = fake_site({
            "https://x.example/": (200, GOOD_HTML, {}),
            "https://x.example/llms.txt": (200, "<!DOCTYPE html><html>soft 404</html>", {}),
        })
        by_id = {c["id"]: c for c in run("https://x.example/", fetcher=site)["checks"]}
        self.assertEqual(by_id["llms"]["points"], 0)


if __name__ == "__main__":
    unittest.main()
