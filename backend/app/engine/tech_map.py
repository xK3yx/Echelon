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


def _tools(*names: str) -> SkillAlias:
    return SkillAlias(tech=names)


def _elements(*ids: str) -> SkillAlias:
    return SkillAlias(elements=ids)


# Office tools: their commodities are not in COMMODITY_ELEMENTS, so they add no elements.
_EXCEL = _tools("Microsoft Excel")
_OFFICE = _tools("Microsoft Office software")

_WEB_PROGRAMMING = _elements(*_PROGRAMMING)
_AGILE = _elements("2.C.1.a", "2.B.1.b")
_HEALTH_IT = SkillAlias(elements=("2.C.3.a",), tech=("Electronic health record EHR software",))
_EVENTS = _elements("2.C.1.a", "2.B.1.b", "2.B.5.a")
_SPEAKING = _elements("2.A.1.d")
_CLERICAL = _elements("2.C.1.b")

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
    # The app's own suggestions (frontend/src/lib/skills.ts).
    "java": _tools("Oracle Java"),
    "rust": _tools("Rust programming language"),
    # Without this the strict fuzzy match picks the parallel library "pMatlab".
    "matlab": _tools("The MathWorks MATLAB"),
    "html": _tools("Hypertext markup language HTML"),
    "css": _tools("Cascading style sheets CSS"),
    "next.js": _tools("React"),
    "angular": _tools("Google Angular"),
    "rest apis": _WEB_PROGRAMMING,
    "websockets": _WEB_PROGRAMMING,
    "deep learning": SkillAlias(elements=_MODELLING.elements, tech=("TensorFlow", "PyTorch")),
    "natural language processing": _MODELLING,
    "computer vision": _MODELLING,
    "feature engineering": _MODELLING,
    "reinforcement learning": _MODELLING,
    "spark": _tools("Apache Spark"),
    "mlops": _WEB_PROGRAMMING,
    "ci/cd": SkillAlias(elements=_PROGRAMMING, tech=("Jenkins CI",)),
    "cloud platforms": _tools(
        "Amazon Web Services AWS software", "Microsoft Azure software", "Google Cloud software"
    ),
    "aws": _tools("Amazon Web Services AWS software"),
    "azure": _tools("Microsoft Azure software"),
    "gcp": _tools("Google Cloud software"),
    "terraform": SkillAlias(elements=("2.C.3.a",), tech=("IBM Terraform",)),
    "ansible": SkillAlias(elements=("2.C.3.a",), tech=("Ansible software",)),
    "infrastructure as code": SkillAlias(
        elements=("2.C.3.a",), tech=("IBM Terraform", "Ansible software")
    ),
    "networking": _elements("2.C.3.a", "2.C.9.a"),
    "system design": _elements("2.B.4.g", "2.B.3.b"),
    "database design": _elements("2.C.3.a", "2.B.4.g"),
    "performance tuning": _elements("2.C.3.a", "2.B.3.k"),
    "data warehousing": SkillAlias(elements=("2.C.3.a",), tech=("Teradata Database", "Snowflake")),
    "network security": _elements("2.C.3.a", "2.C.9.a", "2.C.8.a"),
    "cryptography": SkillAlias(elements=("2.C.3.a", "2.C.4.a"), tech=("Encryption software",)),
    "penetration testing": _elements("2.C.3.a", "2.C.8.a"),
    "security frameworks": _elements("2.C.8.a", "2.C.3.a"),
    "incident response": _elements("2.C.8.a", "2.B.3.k"),
    "siem": SkillAlias(elements=("2.C.8.a",), tech=("Splunk Enterprise",)),
    "user research": _elements("2.A.1.f", "2.C.4.e"),
    "wireframing": _elements("2.C.3.c", "2.B.3.b"),
    "prototyping": _elements("2.C.3.c", "2.B.3.b"),
    "visual design": _elements("2.C.3.c", "2.C.9.b"),
    "usability testing": _elements("2.A.1.f", "2.B.4.h"),
    "design systems": _elements("2.C.3.c"),
    "accessibility": _elements("2.C.3.c"),
    "motion design": _tools("Adobe After Effects"),
    "product strategy": _elements("2.C.1.a", "2.C.1.d"),
    "roadmapping": _elements("2.C.1.a"),
    "stakeholder management": _AGILE,
    "agile": _AGILE,
    "scrum": _AGILE,
    "okrs": _elements("2.C.1.a"),
    "data analysis": _elements(*_DATA),
    "business acumen": _elements("2.C.1.a", "2.C.1.c"),
    "requirements gathering": _elements("2.B.4.g"),
    "process modeling": _elements("2.B.4.g", "2.B.3.a"),
    "technical writing": _elements("2.A.1.c", "2.C.7.a"),
    "documentation tools": _elements("2.A.1.c"),
    "communication": _elements("2.A.1.d", "2.A.1.c"),
    "presentation": _SPEAKING,
    "flutter": _WEB_PROGRAMMING,
    "mobile ui patterns": _elements("2.C.3.c", "2.B.3.e"),
    "app store publishing": _elements("2.C.3.a"),
    "smart contracts": _tools("Solidity"),
    "blockchain fundamentals": _elements("2.C.3.a"),
    "web3.js": _tools("JavaScript", "Solidity"),
    "health it systems": _HEALTH_IT,
    "hl7/fhir": _HEALTH_IT,
    "clinical workflow": _elements("2.C.5.a"),
    "privacy & compliance": _elements("2.C.8.b"),
    "seo": _elements("2.C.1.d", "2.C.9.b"),
    "paid advertising": SkillAlias(elements=("2.C.1.d",), tech=("Google Ads",)),
    "crm systems": SkillAlias(elements=("2.C.1.e", "2.C.1.d"), tech=("Salesforce software",)),
    "test planning": _elements("2.B.3.m"),
    "test automation": SkillAlias(elements=("2.B.3.m",), tech=("Selenium",)),
    "cypress": _elements("2.B.3.e", "2.B.3.m"),
    "api testing": _elements("2.B.3.m", "2.B.3.e"),
    # What people write on CVs.
    "excel": _EXCEL,
    "pivot tables": _EXCEL,
    "spreadsheets": _EXCEL,
    "microsoft office": _OFFICE,
    "ms office": _OFFICE,
    "powerpoint": _tools("Microsoft PowerPoint"),
    "word": _tools("Microsoft Word"),
    "data entry": _CLERICAL,
    "typing": _CLERICAL,
    "report writing": _elements("2.A.1.c"),
    "public speaking": _SPEAKING,
    "presentation skills": _SPEAKING,
    "teamwork": _elements("2.B.1.b"),
    "leadership": _elements("2.C.1.a", "2.B.5.d"),
    "problem solving": _elements("2.B.2.i"),
    "sales": _elements("2.C.1.d", "2.B.1.c"),
    "bookkeeping": _elements("2.C.1.c"),
    "cash handling": _elements("2.C.1.c", "2.C.1.e"),
    "call handling": _elements("2.C.1.e", "2.A.1.b"),
    "event planning": _EVENTS,
    "event organization": _EVENTS,
    "training": _elements("2.B.1.e", "2.C.6"),
    "cooking": _elements("2.C.2.b"),
    "driving": _elements("2.B.3.h", "2.C.10"),
    "editing": _elements("2.C.7.a", "2.A.1.c"),
    "translation": _elements("2.C.7.b", "2.C.7.a"),
    # Not the "Social media sites" tool: its commodity would claim programming.
    "social media": _elements("2.C.9.b", "2.C.1.d"),
    "project management": _elements("2.C.1.a", "2.B.1.b"),
}
