"""Raccourcis pour fabriquer des assertions par les vraies routes."""


def assertion(c, ref, enonce, nature="declaration", polarite="affirmative", certitude="ferme", fragment=None, famille=None, **attrs):
    f = c.op("M09.1", {"citation": ref, "locuteur": attrs.pop("locuteur", None)})["code"]
    c.op("M09.2", {"propositions": [{"enonce": enonce, "fragment": fragment}]}, f)
    c.op("M09.3", {"codages": [{"rang": 1, "nature": nature}]}, f)
    c.op("M09.4", {"attributs": [{"rang": 1, "polarite": polarite, "certitude": certitude, **attrs}]}, f)
    return c.op("M09.5", {"famille": famille}, f)["crees"][0]


def section(r, k):
    return r["sections"][str(k)]["sortie"]
