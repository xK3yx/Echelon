"""The eight career families and the SOC major group each one covers."""

FAMILIES: list[str] = [
    "Computing and maths",
    "Engineering and science",
    "Health",
    "Education and social",
    "Arts, design and media",
    "Business and finance",
    "Trades, services and technical",
    "Public service and law",
]

_MAJORS_BY_FAMILY: dict[str, tuple[str, ...]] = {
    "Computing and maths": ("15",),
    "Engineering and science": ("17", "19"),
    "Health": ("29", "31"),
    "Education and social": ("21", "25", "39"),
    "Arts, design and media": ("27",),
    "Business and finance": ("11", "13", "41", "43"),
    "Trades, services and technical": ("35", "37", "45", "47", "49", "51", "53"),
    "Public service and law": ("23", "33", "55"),
}

FAMILY_BY_SOC_MAJOR: dict[str, str] = {
    major: family for family, majors in _MAJORS_BY_FAMILY.items() for major in majors
}


def family_for(onet_code: str) -> str:
    """Family for an O*NET-SOC code such as ``15-2051.00``; KeyError on an unknown major group."""
    return FAMILY_BY_SOC_MAJOR[onet_code[:2]]
