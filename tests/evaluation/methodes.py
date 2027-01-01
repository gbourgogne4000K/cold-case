"""Emploi réel de chaque extension sur les pièces visibles du lot pilote. Aucune valeur ne vient du corrigé."""
from tests.modules.outils import hypothese, test_t


def x01(c):
    a = {"affaire": "11-208"}
    f = c.op("X01.1", {"question": "Comparer le vernis des quatre objets", **a, "lignes": [{"id": o, "objet": o, "examen": "vernis", "citation": "S001@1:L02"} for o in ("levier", "cadenas", "grille", "gant")]})["code"]
    rep = lambda o, n, nature, t, s="S002", **k: {"id": f"r{n}{s.lower()}", "citation": f"{s}@1:L{n:02d}", **a, "objet": o, "examen": "vernis", "nature": nature, "contenu": t, **k}  # noqa: E731
    etranger = {**rep("gant", 1, "resultat", "vernis de même composition que l'échantillon", "S004"), "affaire": "08-554"}
    c.op("X01.2", {"cloture": "S002@1:L01", "reponses": [rep("levier", 2, "resultat", "vernis de même composition que l'échantillon"), rep("cadenas", 3, "resultat", "vernis de composition différente"),
                                                       rep("grille", 4, "resultat_negatif", "aucune trace de vernis"), rep("gant", 5, "renvoi", "voir annexe 3", renvoi_vers="annexe 3"), etranger]}, f)
    c.op("X01.3", {}, f), c.op("X01.4", {}, f)
    s = c.get(f"/fiches/{f}")["sections"]["3"]["sortie"]
    assert (s["resultats_explicites"], s["attendues"]) == (3, 4) and {x["ligne"]: x["etat"] for x in s["lignes"]}["gant"] == "renvoi" and s["hors_perimetre"]


def x02(c):
    j = "2014-09-01T{}:00+02:00"
    m = lambda i, ref, reprend=(), **k: {"id": i, "citation": ref, "reprend": list(reprend), "mode": "direct", "debut": j.format("18:00"), **k}  # noqa: E731
    f = c.op("X02.1", {"decisive": "synthese", "maillons": [m("journal", "S001@1:L02", marge=True), m("etape", "S002@1:L02", ["journal"]), m("synthese", "S003@1:L02", ["etape"], certitude="certain"), m("note", "S004@1:L02", ["synthese"], certitude="certain")]})["code"]
    s = c.op("X02.2", {}, f)["sections"]["2"]["sortie"]
    assert any(p["champ"] == "heure" and p["introduit_par"] == "etape" for p in s["precisions"]) and s["repetitions"] == ["note"]
    c.op("X02.3", {"recherche": ["rouleaux de l'enregistreur de niveau"]}, f), c.op("X02.4", {}, f)


def x03(c, autre="KT-?82"):
    f = c.op("X03.1", {"fragments": [{"id": "photo", "citation": "S001@1:L02", "lecture": "KT-5?2", "genre": "reference"}, {"id": "etiquette", "citation": "S002@1:L02", "lecture": autre, "genre": "reference"}]})["code"]
    c.op("X03.2", {"nom": "registre des caisses", "complet": "non", "candidats": [{"code": x, "citation": f"S003@1:L{i:02d}"} for i, x in enumerate(("KT-512", "KT-582", "KT-592", "KT-682"), 2)]}, f)
    s = c.op("X03.3", {"meme_identifiant": True}, f)["sections"]["3"]["sortie"]
    assert s["retenus"] == ["KT-582"]
    c.op("X03.4", {"controle": "Lire les feuillets manquants", "document": "feuillets 5 et 6 du registre"}, f)


def x04(c):
    pts = [{"nom": f"G{i}", "x": "0", "y": y, "z": "1,60"} for i, y in ((1, "0"), (2, "2"), (3, "4"))]
    f = c.op("X04.1", {"zone": "hall", "positions": pts, "obstacles": [{"nom": "cloison", "x1": "2", "y1": "-0,25", "x2": "2", "y2": "0,25", "haut": "1,80", "citation": "S003@1:L02"}],
                       "variantes": [{"nom": "petit modèle", "changements": {"cloison.haut": "1,40"}, "raison": "deux modèles à l'inventaire"}]})["code"]
    c.op("X04.2", {"regards": [{"id": "vue", "details": [{"nom": n, "x": "4", "y": y, "z": "1,60", "citation": "S002@1:L03"} for n, y in (("pendule", "0"), ("sortie", "4"))]}]}, f)
    s = c.op("X04.3", {}, f)["sections"]["3"]["sortie"]["groupes"][0]
    assert s["toutes_variantes"] == ["G2", "G3"] and s["certaines_variantes"] == {"G1": ["petit modèle"]}
    c.op("X04.4", {"document_cotes": "bon de location de la cloison"}, f)


def x05(c):
    hs = [hypothese(c, f"Sortie par {x}") for x in ("le quai", "la halle", "le pont", "la rampe")]
    ticket, peage = test_t(c, hs), test_t(c, hs)
    f = c.op("X05.1", {"question": "Par où le camion est-il sorti ?", "hypotheses": hs, "exclusifs": True, "exhaustifs": True})["code"]
    t = lambda code, doc, a, b, **k: {"test": code, "document": doc, "issues": [{"nom": "favorable", "restent": a}, {"nom": "défavorable", "restent": b}], "si_inexploitable": "chercher ailleurs", "risque_inexploitable": "pièce illisible", "autorise": True, **k}  # noqa: E731
    c.op("X05.2", {"tests": [t(ticket, "ticket de pesée", hs[:1], hs[1:], urgence_conservation="destruction au printemps"), t(peage, "registre du péage", hs[2:], hs[:2])]}, f)
    s = c.op("X05.3", {}, f)["sections"]["3"]["sortie"]
    assert [x["pire_cas"] for x in s["tests"]] == [3, 2] and s["separent_le_plus"] == [peage]
    s = c.op("X05.4", {"conditions_comparables": True}, f)["sections"]["4"]["sortie"]
    assert s["recommandes"] == [peage] and s["conserver_d_abord"][0]["test"] == ticket


EMPLOIS = {"P01": x01, "P02": x02, "P03": x03, "P04": x04, "P05": x05}
