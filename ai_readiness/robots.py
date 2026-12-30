"""A small robots.txt reader that follows RFC 9309 group and longest-match rules."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Group:
    agents: list[str] = field(default_factory=list)
    rules: list[tuple[str, str]] = field(default_factory=list)  # (allow|disallow, path pattern)


def parse(text: str) -> tuple[list[Group], list[str]]:
    """Return the groups and the Sitemap URLs in a robots.txt file."""
    groups: list[Group] = []
    sitemaps: list[str] = []
    current: Group | None = None
    last_was_agent = False
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if current is None or not last_was_agent:
                current = Group()
                groups.append(current)
            current.agents.append(value.lower())
            last_was_agent = True
        elif key in ("allow", "disallow"):
            if current is not None:
                current.rules.append((key, value))
            last_was_agent = False
        elif key == "sitemap":
            sitemaps.append(value)
            last_was_agent = False
        else:
            last_was_agent = False
    return groups, sitemaps


def _pattern_matches(pattern: str, path: str) -> bool:
    regex = re.escape(pattern).replace(r"\*", ".*")
    if regex.endswith(r"\$"):
        regex = regex[:-2] + "$"
    return re.match(regex, path) is not None


def groups_for(groups: list[Group], agent: str) -> list[Group]:
    """The groups that apply to a crawler: its own named groups, or the * groups."""
    token = agent.lower()
    named = [g for g in groups if any(a != "*" and a in token for a in g.agents)]
    if named:
        return named
    return [g for g in groups if "*" in g.agents]


def is_allowed(groups: list[Group], agent: str, path: str = "/") -> bool:
    """Whether a crawler may fetch a path. The longest matching rule wins; allow wins a tie."""
    rules = [r for g in groups_for(groups, agent) for r in g.rules]
    best: tuple[int, bool] | None = None
    for kind, pattern in rules:
        if kind == "disallow" and pattern == "":
            continue  # An empty Disallow allows everything.
        if _pattern_matches(pattern, path):
            length = len(pattern)
            allowed = kind == "allow"
            if best is None or length > best[0] or (length == best[0] and allowed):
                best = (length, allowed)
    return True if best is None else best[1]


def has_named_group(groups: list[Group], agent: str) -> bool:
    token = agent.lower()
    return any(a != "*" and a in token for g in groups for a in g.agents)
