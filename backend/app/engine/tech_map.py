"""Curated map from O*NET technology commodity to the elements it implies.

This is deliberately hand-written rather than derived from the data. Deriving it from
co-occurrence (mean importance of each element across occupations that list a tech) was
tried and rejected: generic elements such as Engineering and Technology or Mathematics
outrank the specific one. In the full 31.0 snapshot Python is listed by 131 occupations and
Programming never reaches the top 2 by mean IM or by lift. A commodity-level map is stable,
reviewable and only claims what a tool category genuinely says about skills.

Commodities not listed here (office suites, e-mail, operating systems and so on) add no
elements: generic tools say nothing about an occupation's skills.
"""

from __future__ import annotations

_PROGRAMMING = ("2.B.3.e", "2.C.3.a")
_DATA = ("2.C.3.a", "2.C.4.a")
_DATABASE = ("2.C.3.a",)
_CAD = ("2.C.3.b", "2.C.3.c")
_MEDIA = ("2.C.3.c", "2.C.9.b")

COMMODITY_ELEMENTS: dict[str, tuple[str, ...]] = {
    "Object or component oriented development software": _PROGRAMMING,
    "Development environment software": _PROGRAMMING,
    "Web platform development software": _PROGRAMMING,
    "Program testing software": _PROGRAMMING,
    "Application server software": _PROGRAMMING,
    "Web page creation and editing software": _PROGRAMMING,
    "Analytical or scientific software": _DATA,
    "Business intelligence and data analysis software": _DATA,
    "Data base user interface and query software": _DATABASE,
    "Data base management system software": _DATABASE,
    "Data base reporting software": _DATABASE,
    "Computer aided design CAD software": _CAD,
    "Computer aided manufacturing CAM software": _CAD,
    "Graphics or photo imaging software": _MEDIA,
    "Desktop publishing software": _MEDIA,
    "Video creation and editing software": _MEDIA,
    "Accounting software": ("2.C.1.c",),
    "Financial analysis software": ("2.C.1.c",),
    "Geographic information system": ("2.C.4.g",),
    "Map creation software": ("2.C.4.g",),
    "Medical software": ("2.C.5.a",),
}
