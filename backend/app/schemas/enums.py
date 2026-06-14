"""Valori controllati (enum) per il profilo. Tutti dichiarati come Literal per Pydantic.

Le stringhe sono in italiano perché compaiono nel JSON finale incluso nel SKILL.md
(la fonte autorevole è in italiano, vedi SKILL.md.example).
"""

from typing import Literal

Confidence = Literal["alta", "media", "bassa"]

Level = Literal["principiante", "intermedio", "avanzato"]

MotivationType = Literal[
    "amotivazione",
    "esterna",
    "introiettata",
    "identificata",
    "integrata",
    "intrinseca",
]
"""Spettro SDT. Il profilo può combinare due tipi via narrative_description
(es. "identificata con elementi di introiezione") — il campo predominant_type
contiene il tipo dominante."""

GoalOrientation = Literal[
    "padronanza-approccio",
    "padronanza-evitamento",
    "performance-approccio",
    "performance-evitamento",
]

MindsetBelief = Literal["fissa", "mista", "plastica"]

ApproachTendency = Literal["profondo", "superficiale", "strategico", "misto"]

InterviewQuality = Literal["alta", "media", "bassa"]

Block = Literal[1, 2, 3, 4, 5]
