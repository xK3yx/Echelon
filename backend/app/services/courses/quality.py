"""Which search results are courses worth showing, and what to call them."""

from __future__ import annotations

import re
import unicodedata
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


# Languages a title names when the course is taught in them.
_OTHER_LANGUAGES = (
    "hindi|urdu|hinglish|tamil|telugu|bengali|bangla|marathi|punjabi|malayalam|kannada|gujarati"
    "|nepali|sinhala|arabic|spanish|french|german|italian|portuguese|russian|turkish|indonesian"
    "|chinese|mandarin|japanese|korean|vietnamese|thai|persian|farsi|pashto"
)
# Not when the word only describes what follows ("Trends in Japanese Management").
_IN_LANGUAGE = re.compile(
    rf"\b(?:in|en)\s+(?:{_OTHER_LANGUAGES})\b"
    r"(?!\s+(?!(?:for|with|and|or|language|full|course|tutorial|by|from|step|beginners)\b)[^\W\d_])",
    re.IGNORECASE,
)
# "Python Tutorial (Hindi)", "... | Urdu/Hindi". Only languages seen tagged this way on courses.
_LANGUAGE_TAG = re.compile(
    r"(?:[(\[|]\s*(?:hindi|urdu|hinglish)\b|\b(?:hindi|urdu)\s*/\s*(?:hindi|urdu)\b)",
    re.IGNORECASE,
)
# "How to introduce yourself in French" teaches French to English speakers.
_TEACHES_IT = re.compile(
    r"\b(?:say|phrases|vocabulary|grammar|pronunciation|conversations?|words|sentences|yourself"
    r"|(?<!public )speak(?:ing)?)\b",
    re.IGNORECASE,
)
# Path or subdomain of a course site's version in another language.
_LANGUAGE_CODES = set(
    "ar br bn cn cs da de el es fi fr he hi hu id it ja jp ko kr mx nl no pl pt ro ru sv th tr tw"
    " ur vi zh".split()
)
_LANGUAGE_PATHS = {
    "arabic", "bengali", "chinese", "espanol", "french", "german", "hindi", "italian",
    "japanese", "korean", "portuguese", "spanish", "swahili", "ukrainian", "urdu",
}  # fmt: skip
# A whole path segment that is a locale ("de", "pt-br"), not the start of "de-escalation".
_LOCALE_SEGMENT = re.compile(r"([a-z]{2})(?:-(?:[a-z]{2}|hans|hant))?")
# Universities name departments by subdomain: cs.stanford.edu is not Czech.
_UNIVERSITY_HOST = re.compile(r"\.(?:edu|ac)(?:\.[a-z]{2})?$")


def _mostly_non_latin(title: str) -> bool:
    letters = [c for c in title if c.isalpha()]
    other = sum(not unicodedata.name(c, "").startswith(("LATIN", "FULLWIDTH")) for c in letters)
    return other * 2 > len(letters)


def _other_language_page(url: str) -> bool:
    parts = urlsplit(url.strip())
    netloc = parts.netloc.lower().removeprefix("www.")
    host = netloc.split(".")
    path = [p.lower() for p in parts.path.split("/") if p]
    if len(host) > 2 and host[0] in _LANGUAGE_CODES and not _UNIVERSITY_HOST.search(netloc):
        return True
    locale = _LOCALE_SEGMENT.fullmatch(path[0]) if path else None
    if locale and locale[1] in _LANGUAGE_CODES:
        return True
    if host[0] == "freecodecamp" and _LANGUAGE_PATHS & set(path[:2]):
        return True
    query = dict(parse_qsl(parts.query))
    code = (query.get("hl") or query.get("lang") or "").split("-")[0].lower()
    return code in _LANGUAGE_CODES


def is_not_english(title: str, url: str) -> bool:
    """The course is taught in another language, going by its title and address. An English
    course that teaches a language ("Spanish for beginners") is not."""
    if _mostly_non_latin(title) or _other_language_page(url) or _LANGUAGE_TAG.search(title):
        return True
    named = _IN_LANGUAGE.search(title)
    if not named:
        return False
    return "english" in title.lower() or not _TEACHES_IT.search(title)
