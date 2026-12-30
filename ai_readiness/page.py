"""Read the parts of an HTML page that search engines and AI assistants use."""

from __future__ import annotations

import json
from html.parser import HTMLParser


class PageReader(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.lang = ""
        self.meta: dict[str, str] = {}
        self.canonical = ""
        self.h1 = 0
        self.json_ld: list[str] = []
        self.words = 0
        self._in_title = False
        self._in_jsonld = False
        self._jsonld_buf = ""
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang", "")
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or "").lower()
            if key and key not in self.meta:
                self.meta[key] = a.get("content", "")
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonical = a.get("href", "")
        elif tag == "h1":
            self.h1 += 1
        if tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._in_jsonld = True
            self._jsonld_buf = ""
        if tag in self.SKIP:
            self._skip += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag == "script" and self._in_jsonld:
            self.json_ld.append(self._jsonld_buf)
            self._in_jsonld = False
        if tag in self.SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._in_jsonld:
            self._jsonld_buf += data
            return
        if self._in_title:
            self.title += data
            return
        if not self._skip:
            self.words += len(data.split())


def schema_types(blocks: list[str]) -> tuple[set[str], int]:
    """All @type values in the JSON-LD blocks, and how many blocks failed to parse."""
    types: set[str] = set()
    broken = 0

    def walk(node):
        if isinstance(node, dict):
            t = node.get("@type")
            if isinstance(t, str):
                types.add(t)
            elif isinstance(t, list):
                types.update(x for x in t if isinstance(x, str))
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    for block in blocks:
        try:
            walk(json.loads(block))
        except ValueError:
            broken += 1
    return types, broken


def read(html: str) -> PageReader:
    reader = PageReader()
    reader.feed(html)
    reader.close()
    reader.title = " ".join(reader.title.split())
    return reader
