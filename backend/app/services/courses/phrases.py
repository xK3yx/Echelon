"""What to search for, per O*NET element that can be a gap.

An element name alone ("Economics and Accounting", "Science") drifts into school syllabuses and
academic overviews, so each one has a hand-written phrase aimed at an adult beginner. The basic
elements are never gaps (see engine/evidence.py) and have none.
"""

from __future__ import annotations

# Gaps in these may be answered with material made for teachers and trainers.
TEACHING_ELEMENTS = frozenset({"2.B.1.e", "2.C.6"})

SEARCH_PHRASES: dict[str, str] = {
    "2.A.1.e": "practical maths for adults beginners",
    "2.A.1.f": "scientific method and research skills for beginners",
    "2.B.1.c": "persuasion skills at work for beginners",
    "2.B.1.d": "negotiation skills for beginners",
    "2.B.1.e": "how to train and instruct adults for beginners",
    "2.B.1.f": "customer service skills for beginners",
    "2.B.3.a": "business requirements and operations analysis for beginners",
    "2.B.3.b": "product and technology design process for beginners",
    "2.B.3.c": "how to choose the right tools and equipment for a job",
    "2.B.3.d": "equipment and systems installation basics for beginners",
    "2.B.3.e": "computer programming for absolute beginners",
    "2.B.3.g": "monitoring industrial equipment and gauges for beginners",
    "2.B.3.h": "machine operation and control basics for beginners",
    "2.B.3.j": "preventive equipment maintenance basics for beginners",
    "2.B.3.k": "technical troubleshooting skills for beginners",
    "2.B.3.l": "repair skills for machines and equipment for beginners",
    "2.B.3.m": "quality control and inspection basics for beginners",
    "2.B.4.g": "systems analysis for beginners",
    "2.B.4.h": "measuring and improving system performance for beginners",
    "2.B.5.b": "budgeting and financial management for new managers",
    "2.B.5.c": "inventory and materials management for beginners",
    "2.B.5.d": "people management skills for new managers",
    "2.C.1.a": "business management fundamentals for beginners",
    "2.C.1.b": "office administration skills for beginners",
    "2.C.1.c": "accounting and economics basics for beginners",
    "2.C.1.d": "sales and marketing fundamentals for beginners",
    "2.C.1.e": "customer service and client care for beginners",
    "2.C.1.f": "human resources fundamentals for beginners",
    "2.C.10": "transportation and logistics basics for beginners",
    "2.C.2.a": "manufacturing production processes for beginners",
    "2.C.2.b": "food production and food safety for beginners",
    "2.C.3.a": "computer fundamentals for adult beginners",
    "2.C.3.b": "engineering fundamentals for beginners",
    "2.C.3.c": "design principles and technical drawing for beginners",
    "2.C.3.d": "building construction basics for beginners",
    "2.C.3.e": "mechanical systems and machines basics for beginners",
    "2.C.4.a": "maths refresher algebra and statistics for adults",
    "2.C.4.b": "physics for adult beginners",
    "2.C.4.c": "chemistry for adult beginners",
    "2.C.4.d": "biology for adult beginners",
    "2.C.4.e": "introduction to psychology for beginners",
    "2.C.4.f": "introduction to sociology and anthropology for beginners",
    "2.C.4.g": "geography and mapping basics for beginners",
    "2.C.5.a": "medical terminology and anatomy for beginners",
    "2.C.5.b": "counselling skills introduction for beginners",
    "2.C.6": "adult education and training design for beginners",
    "2.C.7.b": "learning a foreign language as an adult beginner",
    "2.C.7.c": "art and design fundamentals for adult beginners",
    "2.C.7.d": "introduction to history and archaeology for adults",
    "2.C.7.e": "introduction to philosophy and ethics for adults",
    "2.C.8.a": "workplace safety and security basics for beginners",
    "2.C.8.b": "introduction to law and government for beginners",
    "2.C.9.a": "telecommunications and networking basics for beginners",
    "2.C.9.b": "communications and digital media skills for beginners",
}


def search_phrase(element_id: str, element_name: str) -> str:
    """The phrase for a gap. Results stored before basic skills stopped being gaps still hold
    some, so an element without a phrase gets a plain one."""
    return SEARCH_PHRASES.get(element_id, f"{element_name} for adult beginners")
