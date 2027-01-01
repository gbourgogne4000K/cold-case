import math
import random

import pytest

from tests.analysis.vues import verifier_vues

PTS = [{"nom": f"P{i}", "x": "0", "y": str(y), "z": "1,60"} for i, y in ((1, 0), (2, 2), (3, 4))]
ECRAN = {"nom": "ecran", "x1": "2", "y1": "-0,25", "x2": "2", "y2": "0,25", "haut": "1,80", "citation": "S001@1:L01"}
BAS = [{"nom": "écran abaissé", "changements": {"ecran.haut": "1,40"}, "raison": "autre relevé"}]
A, B = ({"nom": n, "x": "4", "y": y, "z": "1,60", "citation": "S001@1:L02"} for n, y in (("A", "0"), ("B", "4")))


@pytest.fixture
def c(client):
    client.importer("plan.txt", "L01 — Écran opaque de 1,80 m à deux mètres du mur.\nL02 — Le témoin décrit l'horloge A et la porte B.")
    return client


def _f(c, **k):
    f = c.op("X04.1", {"zone": "hall", "positions": PTS, "obstacles": [ECRAN], "variantes": BAS, **k})["code"]
    c.op("X04.2", {"regards": [{"id": "vue", "details": [A, B]}]}, f)
    return f


@pytest.mark.recette("X04")
@pytest.mark.couvre("X04.1", "X04.2", "X04.3", "X04.4")
def test_trois_positions_et_ecran(c):
    f = _f(c)
    g = c.op("X04.3", {}, f)["sections"]["3"]["sortie"]["groupes"][0]
    ref = "cotes de référence"
    assert g["par_variante"] == {ref: ["P2", "P3"], "écran abaissé": ["P1", "P2", "P3"]}
    assert g["refus"][ref] == {"P1": [{"cible": "A", "etat": "bloque", "par": ["ecran"]}]}
    assert g["toutes_variantes"] == ["P2", "P3"] and g["certaines_variantes"] == {"P1": ["écran abaissé"]} and len(g["temoin"]["segments"]) == 2
    c.op("X04.4", {"document_cotes": "plan d'exécution du hall"}, f)
    lu = c.get(f"/fiches/{f}")
    s = lu["sections"]["4"]["sortie"]
    assert s["cotes_sensibles"] == ["ecran.haut"] and "la présence d'une personne" in s["n_etablit_pas"] and c.get("/pistes")["pistes"][0]["code"] == s["piste"]
    assert lu["sections"]["1"]["sortie"]["points"][0]["position"] and lu["sections"]["2"]["alertes"]
    verifier_vues(lu["vues"], "plan", "matrice", "liste")


def test_maillage_vide_et_pas_trop_fin(c):
    g = {"x_min": "0", "x_max": "1", "y_min": "0", "y_max": "1", "pas": "0,5", "hauteur": "1,60"}
    mur = {**ECRAN, "y1": "-50", "y2": "50"}
    f = _f(c, positions=[], grille=g, obstacles=[mur], variantes=[])
    r = c.op("X04.3", {}, f)
    assert r["sections"]["3"]["sortie"]["points_essayes"] == 9 and r["sections"]["3"]["sortie"]["groupes"][0]["constat"] == "aucun point trouvé avec ces réglages" and "pas une impossibilité" in r["alertes"][0]
    c.op("X04.1", {"zone": "hall", "grille": {**g, "pas": "0,001"}}, statut=422)


def test_observations_successives_et_deplacement(c):
    f = c.op("X04.1", {"zone": "hall", "positions": PTS, "obstacles": [ECRAN, {**ECRAN, "nom": "panneau", "x1": "1", "x2": "1", "y1": "1", "y2": "5", "haut": "3", "depuis": "100"}]})["code"]
    c.op("X04.2", {"regards": [{"id": "avant", "details": [A, B], "instant": "0"}, {"id": "apres", "details": [B], "instant": "101"}]}, f)
    s = c.op("X04.3", {}, f)["sections"]["3"]["sortie"]["groupes"]
    assert s[0]["toutes_variantes"] == ["P2", "P3"] and s[1]["toutes_variantes"] == []          # B caché à tous par le panneau posé à 100 s (P1 le croise à y = 1)
    c.op("X04.2", {"regards": [{"id": "avant", "details": [A], "instant": "0"}, {"id": "apres", "details": [{**B, "y": "-2"}, {**B, "nom": "C", "y": "-4"}], "instant": "1"}]}, f)
    c.op("X04.3", {}, f), c.op("X04.4", {}, f, statut=409)
    # Avant : P2 ou P3. Une seconde après : P1 seulement, à deux mètres de P2.
    lent, limite, vite = (c.op("X04.4", {"vitesse_max": v}, f) for v in ("1,9", "2", "3"))
    d = [r["sections"]["4"]["sortie"]["deplacements"]["cotes de référence"] for r in (lent, limite, vite)]
    assert d[0] == {"statut": "aucun_enchainement", "entre": ["avant", "apres"], "disponible_s": 1, "temoin": None} and "aucun enchaînement" in lent["alertes"][0]
    assert d[1]["statut"] == d[2]["statut"] == "enchainement_possible" and d[1]["temoin"] == d[2]["temoin"] == ["P2", "P1"] and vite["alertes"] == []


@pytest.mark.limite("X04.1", "X04.2", "X04.3", "X04.4")
def test_inverse_refuse(c):
    c.op("X04.1", {"zone": "hall"}, statut=422)
    c.op("X04.1", {"zone": "hall", "positions": PTS, "obstacles": [ECRAN], "variantes": [{**BAS[0], "changements": {"porte.haut": "1"}}]}, statut=422)
    f = c.op("X04.1", {"zone": "hall", "positions": PTS, "obstacles": [ECRAN]})["code"]
    c.op("X04.3", {}, f, statut=409), c.op("X04.4", {}, f, statut=409)
    c.op("X04.2", {"regards": [{"id": "v", "details": [A, B], "meme_regard": "oui"}]}, f, statut=409)
    c.op("X04.2", {"regards": [{"id": "v", "details": [{**A, "citation": None}]}]}, f, statut=422)
    # D'un seul regard étroit, P2 ne couvre plus les deux cibles ; large, si.
    for k, attendu in (("0,2", []), ("2", ["P2", "P3"])):
        c.op("X04.2", {"regards": [{"id": "v", "details": [A, B], "meme_regard": "oui", "demi_ouverture": k}]}, f)
        assert c.op("X04.3", {}, f)["sections"]["3"]["sortie"]["groupes"][0]["toutes_variantes"] == attendu


def test_angle_exact_contre_trigonometrie():
    from backend.analysis.inverse import meme_regard
    g = random.Random(5)
    for _ in range(3000):
        o, a, b = ([g.randint(-9, 9), g.randint(-9, 9), 0] for _ in range(3))
        if o in (a, b):
            continue
        k = g.randint(1, 40) / 10
        x = abs(math.atan2(a[1] - o[1], a[0] - o[0]) - math.atan2(b[1] - o[1], b[0] - o[0]))
        x = min(x, 2 * math.pi - x)
        if abs(x - 2 * math.atan(k)) > 1e-9:
            from fractions import Fraction
            assert meme_regard(o, [a, b], Fraction(round(k * 10), 10)) == (x < 2 * math.atan(k)), (o, a, b, k)
