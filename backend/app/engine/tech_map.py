"""Curated map from O*NET technology commodity to the elements it implies.

This is deliberately hand-written rather than derived from the data. Deriving it from
co-occurrence (mean importance of each element across occupations that list a tech) was
tried and rejected: generic elements such as Engineering and Technology or Mathematics
outrank the specific one. In the full 31.0 snapshot Python is listed by 131 occupations and
Programming never reaches the top 2 by mean IM or by lift. A commodity-level map is stable,
reviewable and only claims what a tool category genuinely says about skills.

Commodities not listed here (office suites, e-mail, operating systems and so on) add no
elements: generic tools say nothing about an occupation's skills.

Skill aliases (SKILL_ALIASES) are the second hand-written map. Some free-text skills that
people really write, such as "Machine learning", "Data visualization" and "SQL", have no
O*NET element of their own and no exact or fuzzy technology match. An alias maps the
lower-cased skill to the closest O*NET elements and technology examples. Technology
examples bring their elements through the commodity map above. Entries the loaded release
lacks are ignored by the normaliser, so an alias can only ever add real O*NET entries.
"""

from __future__ import annotations

from dataclasses import dataclass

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


@dataclass(frozen=True)
class SkillAlias:
    elements: tuple[str, ...] = ()
    tech: tuple[str, ...] = ()


_BI_TOOLS = ("Tableau", "Microsoft Power BI")
# Science (skill) and Physics (knowledge): not 2.C.3.e Mechanical, which is machines and tools.
_PHYSICS = SkillAlias(elements=("2.A.1.f", "2.C.4.b"))
# O*NET has Mathematics as both a skill and a knowledge area.
_MATHS = SkillAlias(elements=("2.A.1.e", "2.C.4.a"))
# Designing a study is Science; 2.B.3.b Technology Design is about designing technology.
_RESEARCH = SkillAlias(elements=("2.A.1.f",))
_PSYCHOLOGY = SkillAlias(elements=("2.C.4.e",))

# Medicine and Dentistry knowledge, and Service Orientation (helping people).
_FIRST_AID = SkillAlias(elements=("2.B.1.f", "2.C.5.a"))
# Instructing and Education and Training: what O*NET rates for Exercise Trainers. Therapy and
# Counseling is about treating dysfunction, so it is not used.
_COACHING_EXERCISE = SkillAlias(elements=("2.B.1.e", "2.C.6"))
_TRAINER = SkillAlias(elements=("2.B.1.e", "2.B.1.f", "2.C.1.e", "2.C.6"))
# 2.C.1.b Administrative is O*NET's clerical knowledge (records, filing).
_CATALOGUING = SkillAlias(elements=("2.C.1.b",))
_AB_TESTING = SkillAlias(elements=("2.A.1.e", "2.A.1.f"))
_DATA_CLEANING = SkillAlias(elements=("2.C.3.a", "2.C.4.a"))
_MODELLING = SkillAlias(elements=("2.B.3.e", "2.C.3.a", "2.C.4.a"))

_COACHING = SkillAlias(elements=("2.B.1.e", "2.B.1.f", "2.C.6"))
_CUSTOMER_SERVICE = SkillAlias(elements=("2.B.1.f", "2.C.1.e"))

# O*NET tools whose names are ordinary words or people's names: never matched inside a phrase.
EVERYDAY_WORD_TOOLS = frozenset(
    """Abbott Ada Algae Analyze Aztec Bash Blackboard Blender Blink Bootstrap Bowtie Cents
    Chef Clipper Compilers Cyclone Debuggers Decompilers Diameter Dig Emulators Excavator FEAR
    Ferret Flask Forth Gazebo Go HARVEST Honeypot Hotspot JET Julia Kismet Loom MAGIC Mendel
    Paintbrush Pascal Piazza Postman PRINCE Profilers PUFF Puppet React REDUCE Route Ruby
    SAND Scheme Seesaw Shiny Slack Snort Square Squeegee Swift TANKS Velvet
    Zoom""".split()
)

# Keys are lower-cased free-text skills. Spellings checked against the 31.0 snapshot.
SKILL_ALIASES: dict[str, SkillAlias] = {
    "machine learning": SkillAlias(
        elements=("2.C.4.a", "2.C.3.a", "2.B.3.e"),
        tech=("TensorFlow", "PyTorch", "Scikit-learn", "Keras"),
    ),
    "data visualization": SkillAlias(tech=_BI_TOOLS),
    "data visualisation": SkillAlias(tech=_BI_TOOLS),
    "sql": SkillAlias(tech=("Structured query language SQL",)),
    "classical mechanics": _PHYSICS,
    "quantum mechanics": _PHYSICS,
    "statistical mechanics": _PHYSICS,
    "theoretical physics": _PHYSICS,
    "thermodynamics": _PHYSICS,
    "electromagnetism": _PHYSICS,
    "linear algebra": _MATHS,
    "calculus": _MATHS,
    "probability": _MATHS,
    "differential equations": _MATHS,
    "optimisation": _MATHS,
    "optimization": _MATHS,
    "statistics": _MATHS,
    "experiment design": _RESEARCH,
    "experimental design": _RESEARCH,
    "research design": _RESEARCH,
    "survey design": _RESEARCH,
    "cognitive psychology": _PSYCHOLOGY,
    "social psychology": _PSYCHOLOGY,
    "first aid": _FIRST_AID,
    "cpr": _FIRST_AID,
    "first aid and cpr": _FIRST_AID,
    "first aid and cpr certified": _FIRST_AID,
    "exercise technique": _COACHING_EXERCISE,
    "strength conditioning": _COACHING_EXERCISE,
    "strength and conditioning": _COACHING_EXERCISE,
    "strength conditioning programmes": _COACHING_EXERCISE,
    "strength and conditioning programmes": _COACHING_EXERCISE,
    "personal trainer": _TRAINER,
    "personal training": _TRAINER,
    "certified personal trainer": _TRAINER,
    "cataloguing": _CATALOGUING,
    "cataloging": _CATALOGUING,
    "catalogued": _CATALOGUING,
    "a/b testing": _AB_TESTING,
    "a/b test design": _AB_TESTING,
    "dataset cleaning": _DATA_CLEANING,
    "data cleaning": _DATA_CLEANING,
    "transformer models": _MODELLING,
    "coaching": _COACHING,
    "teaching": _COACHING_EXERCISE,
    "customer service": _CUSTOMER_SERVICE,
    "group instruction": _COACHING_EXERCISE,
    "group class instruction": _COACHING_EXERCISE,
    "group classes": _COACHING_EXERCISE,
    "group fitness instruction": _COACHING_EXERCISE,
    "information retrieval": _CATALOGUING,
    "strength program planning": _COACHING_EXERCISE,
    "strength programme planning": _COACHING_EXERCISE,
    "exercise program planning": _COACHING_EXERCISE,
    "exercise programme planning": _COACHING_EXERCISE,
    "exercise programming": _COACHING_EXERCISE,
    "exercise technique teaching": _COACHING_EXERCISE,
}
