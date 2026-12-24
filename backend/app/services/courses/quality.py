"""Which search results are courses worth showing, and what to call them."""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, unquote, urlsplit

# Titles made for a school syllabus, which a gap-skill search easily drifts into.
_SCHOOL_SYLLABUS = re.compile(
    r"\b(?:CBSE|ICSE|GCSE|class[ -]?(?:9|1[0-2])(?!-)|grade[ -]?(?:1[0-2]|[1-9])(?!-)"
    r"|o[ -]level|a[ -]level(?!\s+of\b))s?\b",
    re.IGNORECASE,
)
_TEACHER_TITLE = re.compile(
    r"\b(?:teachers?|educators?|teaching|classrooms?|lesson plans?|K[- ]?12)\b", re.IGNORECASE
)
_TEACHER_DESCRIPTION = re.compile(
    r"\bfor\s+(?:[\w'’-]+\s+)?(?:teachers|educators)\b|\blesson plans?\b", re.IGNORECASE
)

_SEARCH_PARAMS = {"q", "query", "search", "search_query"}
_LISTING_PARTS = {
    "search", "results", "topic", "topics", "browse", "category", "categories", "catalog",
    "catalogue", "tag", "tags", "directory",
}  # fmt: skip

# A bare domain ends in lower case: "ASP.NET/C#" is a title, not an address.
_URL = re.compile(
    r"(?:https?://|www\.)\S+|(?<![\w.])[\w-]+(?:\.[\w-]+)*\.(?-i:com|org|net|edu)/\S*",
    re.IGNORECASE,
)
_SITE_ENDING = re.compile(
    r"\s*[|\-–—]\s*(?:Udemy|Coursera|edX|Skillshare|Pluralsight|LinkedIn Learning|DataCamp"
    r"|YouTube|Kaggle|freeCodeCamp(?:\.org)?)\s*$",
    re.IGNORECASE,
)
_HEADING = re.compile(r"(?:^|\s)#{1,6}[ \t]+([^\n#]+)")
_MAX_HEADING = 100


def is_school_syllabus(title: object) -> bool:
    return isinstance(title, str) and _SCHOOL_SYLLABUS.search(title) is not None


def is_for_teachers(title: str, description: str) -> bool:
    return bool(_TEACHER_TITLE.search(title) or _TEACHER_DESCRIPTION.search(description))


def is_listing_page(url: str) -> bool:
    """A search, topic or catalogue page (or a site's home page) rather than one course."""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.")
    path = [p.lower() for p in parts.path.split("/") if p]
    if not path:
        return True
    if _SEARCH_PARAMS & {key.lower() for key, _ in parse_qsl(parts.query)}:
        return True
    if _LISTING_PARTS & set(path) or path[-1] in {"courses", "courses-all"}:
        return True
    if host == "udemy.com":
        return path[0] == "courses"
    # edx.org/learn/<subject> is a subject page; a course has more after the subject.
    return host == "edx.org" and path[0] == "learn" and len(path) == 2


def _strip_title(text: str) -> str:
    text = _URL.sub("", text).strip(" \t|-–—:")
    while _SITE_ENDING.search(text):
        text = _SITE_ENDING.sub("", text)
    return text.strip()


def _words_from_url(url: str) -> str:
    parts = urlsplit(url.strip())
    for segment in reversed([p for p in parts.path.split("/") if p]):
        stem = unquote(segment).rsplit(".", 1)[0]
        words = " ".join(re.split(r"[-_+\s]+", stem)).strip()
        if any(c.isalpha() for c in words):
            return words[0].upper() + words[1:]
    return parts.netloc.removeprefix("www.") or "Course"


def clean_title(title: str, url: str, description: str) -> str:
    """A title a person can read: never a URL, and without the site's name on the end. A
    missing one comes from the description's first heading, else the URL's last part."""
    text = _strip_title(title or "")
    if text:
        return text
    heading = _HEADING.search(description or "")
    if heading:
        text = _strip_title(heading.group(1)[:_MAX_HEADING])
    return text or _words_from_url(url)
