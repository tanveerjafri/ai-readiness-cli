import unittest

from ai_readiness import robots

TXT = """
User-agent: *
Disallow: /wp-admin/
Allow: /wp-admin/admin-ajax.php

User-agent: GPTBot
User-agent: CCBot
Disallow: /

User-agent: ClaudeBot
Disallow: /private/
Allow: /private/ok$

Sitemap: https://example.com/sitemap.xml
"""


class RobotsTest(unittest.TestCase):
    def setUp(self):
        self.groups, self.sitemaps = robots.parse(TXT)

    def test_groups_and_sitemap(self):
        self.assertEqual(len(self.groups), 3)
        self.assertEqual(self.sitemaps, ["https://example.com/sitemap.xml"])

    def test_named_block(self):
        self.assertFalse(robots.is_allowed(self.groups, "GPTBot", "/"))
        self.assertFalse(robots.is_allowed(self.groups, "CCBot", "/page/"))

    def test_star_fallback(self):
        self.assertTrue(robots.is_allowed(self.groups, "OAI-SearchBot", "/"))
        self.assertFalse(robots.is_allowed(self.groups, "OAI-SearchBot", "/wp-admin/x"))
        self.assertTrue(robots.is_allowed(self.groups, "OAI-SearchBot", "/wp-admin/admin-ajax.php"))

    def test_named_group_ignores_star(self):
        # ClaudeBot has its own group, so the * rules don't apply to it.
        self.assertTrue(robots.is_allowed(self.groups, "ClaudeBot", "/wp-admin/"))
        self.assertFalse(robots.is_allowed(self.groups, "ClaudeBot", "/private/x"))
        self.assertTrue(robots.is_allowed(self.groups, "ClaudeBot", "/private/ok"))
        self.assertFalse(robots.is_allowed(self.groups, "ClaudeBot", "/private/ok2"))

    def test_similar_names_do_not_match(self):
        self.assertTrue(robots.is_allowed(self.groups, "Claude-SearchBot", "/"))

    def test_empty_file(self):
        self.assertTrue(robots.is_allowed([], "GPTBot", "/"))

    def test_empty_disallow(self):
        groups, _ = robots.parse("User-agent: *\nDisallow:\n")
        self.assertTrue(robots.is_allowed(groups, "GPTBot", "/"))


if __name__ == "__main__":
    unittest.main()
