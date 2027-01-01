"""Sections périmées, ordre de saisie, instants partagés, rôles répartis : constats M19, M20 et mineurs 10 à 12 du second audit."""
import pytest

from backend.analysis.couvertures import minimales
from tests.extensions import test_x02 as t2
from tests.extensions.test_x01 import REPS, x  # noqa: F401 - montage partagé
from tests.extensions.test_x02 import b  # noqa: F401
from tests.extensions.test_x04 import A as VUE_A
from tests.extensions.test_x04 import B as VUE_B
from tests.extensions.test_x04 import _f as espace
from tests.extensions.test_x04 import c as plan  # noqa: F401
from tests.modules import test_m15 as m15
from tests.modules import test_m17 as m17
from tests.modules import test_m21 as m21
from tests.modules.outils import objet
from tests.modules.test_m11 import ACT, _c, d  # noqa: F401
from tests.modules.test_m17 import dossier  # noqa: F401
from tests.modules.test_m21 import lieux  # noqa: F401
from tests.modules.test_m23 import ecran, lieu, scene  # noqa: F401


def _attend(c, op, f, manque, donnees=None):
    e = c.op(op, donnees or {}, f, statut=409)["erreur"]
    assert e["code"] == "en_attente" and e["details"]["manque"] == manque and "dernière version" in e["message"], e
    return e


# --- M19 : rien ne se conclut sur une section remplacée ---------------------------------------------

def test_m17_occurrence_ajoutee(dossier):  # noqa: F811
    c, f = dossier, m17.jusqu_a(dossier, 4)
    c.op("M17.1", {"occurrences": [*m17.CHAINE, m17.occ("neuf", "S002@1:L02", "avant midi", "Autre départ")]}, f)
    _attend(c, "M17.5", f, "M17.2", {"branches": [{"cle": "neuf", "motif": "abc", "document": "x"}, {"cle": "badge", "motif": "abc"}]})
    _attend(c, "M17.4", f, "M17.2")


def test_x01_reponse_changee_sans_refaire_le_rapprochement(x):  # noqa: F811
    c = x
    c.op("X01.2", {"reponses": REPS}, c.f), c.op("X01.3", {}, c.f), c.op("X01.4", {}, c.f)
    c.op("X01.2", {"reponses": [{**r, "nature": "non_concluant"} if r["id"] == "ra" else r for r in REPS]}, c.f)
    _attend(c, "X01.4", c.f, "X01.3")
    lu = c.get(f"/fiches/{c.f}")
    assert lu["perimees"] == {"3": "X01.3", "4": "X01.3"}
    assert c.op("X01.3", {}, c.f)["sections"]["3"]["sortie"]["constat"].startswith("3 sur 5") and c.op("X01.4", {}, c.f)["perimees"] == {}
    # Le même résultat recalculé ne périme rien ; une demande changée périme toute la suite, même indirectement.
    c.op("X01.3", {}, c.f), c.op("X01.4", {}, c.f)
    c.op("X01.1", {"question": "Comparer", "affaire": "24-117", "lignes": [{"id": "zz", "objet": "E", "citation": "S001@1:L01"}]}, c.f)
    _attend(c, "X01.4", c.f, "X01.2"), _attend(c, "X01.3", c.f, "X01.2")
    assert c.get(f"/fiches/{c.f}")["vues"][0]["type"] == "tableau"


def test_ligne_supprimee_la_fiche_reste_lisible(client):
    """La vue des périodes cherchait une ligne disparue : erreur 500 à chaque lecture de la fiche."""
    c, j = client, "2024-05-03T{}:00+02:00"
    c.importer("d.txt", "L01 — Affaire 24-117. Images du quai."), c.importer("r.txt", "L01 — Affaire 24-117. Images du quai remises.")
    dem = lambda i: {"question": "Images du quai", "affaire": "24-117", "lignes": [{"id": i, "lieu": "quai", "debut": j.format("18:00"), "fin": j.format("22:00"), "citation": "S001@1:L01"}]}  # noqa: E731
    f = c.op("X01.1", dem("q"))["code"]
    c.op("X01.2", {"reponses": [{"id": "r", "citation": "S002@1:L01", "affaire": "24-117", "lieu": "quai", "nature": "resultat", "contenu": "remises", "debut": j.format("18:00"), "fin": j.format("20:00")}]}, f), c.op("X01.3", {}, f)
    c.op("X01.1", dem("autre"), f)
    assert c.get(f"/fiches/{f}")["vues"] and c.get("/modules/X01")["fiches"]


def test_x02_chaine_renommee(b):  # noqa: F811
    c = b
    c.op("X02.2", {}, c.f), c.op("X02.3", {"recherche": ["registre"]}, c.f)
    ms = [{**m, "id": "n" + m["id"], "reprend": ["n" + r for r in m["reprend"]]} for m in t2.CH["maillons"]]
    c.op("X02.1", {"decisive": "nsynthese", "maillons": ms}, c.f)
    _attend(c, "X02.3", c.f, "X02.2", {"recherche": ["registre"]}), _attend(c, "X02.4", c.f, "X02.2")


def test_x04_regards_remplaces(plan):  # noqa: F811
    f = espace(plan)
    plan.op("X04.3", {}, f)
    plan.op("X04.2", {"regards": [{"id": "v1", "details": [VUE_A], "instant": "0"}, {"id": "v2", "details": [VUE_B], "instant": "5"}]}, f)
    _attend(plan, "X04.4", f, "X04.3", {"vitesse_max": "3"})
    plan.op("X04.3", {}, f)
    assert plan.op("X04.4", {"vitesse_max": "3"}, f)["sections"]["4"]["sortie"]["deplacements"]


def test_section_facultative_perimee(lieu):  # noqa: F811
    """M23.5 reprend M23.3 et M23.4 quand elles existent : elle ne les lit pas si la scène a changé depuis."""
    f = scene(lieu, [ecran("1,80")])
    lieu.op("M23.3", {"conditions": [{"nom": "soir", "instant": "22 h", "eclairage": "inconnu", "hypothese": True}]}, f), lieu.op("M23.5", {}, f)
    e = lieu.get(f"/fiches/{f}")["sections"]["1"]["entree"]
    lieu.op("M23.1", {**e, "obstacles": [ecran("1,40")]}, f), lieu.op("M23.2", {}, f)
    _attend(lieu, "M23.5", f, "M23.3")


def test_recalcul_de_la_fiche_remet_tout_a_jour(dossier):  # noqa: F811
    f = m17.jusqu_a(dossier, 4)
    dossier.op("M17.1", {"occurrences": [{**o, "evenement": o["evenement"] + " (précisé)"} for o in m17.CHAINE]}, f)
    assert dossier.get(f"/fiches/{f}")["perimees"]
    r = dossier.post(f"/fiches/{f}/recalcul", {"motif": "occurrences précisées"})
    assert r["erreurs"] == {} and dossier.get(f"/fiches/{f}")["perimees"] == {}


# --- M20 -------------------------------------------------------------------------------------------

def _initial(c, f, *obs):
    c.op("M21.2", {**m21.ETATS, "observations": list(obs)}, f), c.op("M21.3", {}, f)
    r = c.op("M21.4", {"interventions": [{"nom": "secours", "type": "secours", "debut": "8 h 10", "fin": "8 h 12", "citation": "S001@1:L06"}]}, f)
    return r["sections"]["4"]["sortie"]["etats_initiaux"][0], r["etat_operation"]


def test_m21_etat_initial_selon_l_instant_pas_la_saisie(lieux):  # noqa: F811
    f = lieux.op("M21.1", m21.PLAN)["code"]
    obs = [m21.obs("L02", "8 h", "sur la table"), m21.obs("L04", "8 h 5", "sol")]
    assert _initial(lieux, f, *obs) == _initial(lieux, f, *reversed(obs)) == ({"objet": "lampe", "etat": "sol", "statut": "atteste_avant_intervention", "ref": "S001@1:L04"}, "realisee")
    # Deux états au même dernier instant : aucun n'est attesté.
    ex = [m21.obs("L02", "8 h 5", "sur la table"), m21.obs("L04", "8 h 5", "sol")]
    for o in (ex, ex[::-1]):
        e, etat = _initial(lieux, f, *o)
        assert (e["etat"], e["statut"], etat) == (None, "indetermine", "partielle")


# --- Mineurs 10 à 12 -------------------------------------------------------------------------------

def test_m11_repartition_a_trois(d):  # noqa: F811
    objet(d, "ENT", {"libelle": "C"})
    f = d.op("M11.1", {"roles": [{"entite": e, "role": "agent", "avec": "local", "debut": "2014-01-01", "fin": "2014-12-31", "citation": "S001@1:L01"} for e in ("ENT01", "ENT02", "ENT03")]})["code"]
    d.op("M11.2", {"actes": [ACT], "cellules": [_c("droit_acces"), _c("connaissance", "ENT02", ref="S001@1:L03", date="2014-09"), _c("presence", "ENT03", date="2014-10-11")]}, f)
    d.op("M11.4", {"criteres": [{"acte": "ouverture", "necessaires": ["droit_acces", "connaissance", "presence"]}]}, f)
    s = d.op("M11.5", {"variantes": [{"genre": g, "acte": "ouverture", "description": "porte ouverte", "verification": "registre"} for g in ("acces_occasionnel", "partage_d_information", "autre_canal")]}, f)
    assert [x["entites"] for x in s["sections"]["5"]["sortie"]["roles_repartis"]] == [["ENT01", "ENT02", "ENT03"]]


def test_couvertures_minimales_contre_enumeration():
    import random
    from itertools import combinations
    g = random.Random(7)
    for _ in range(300):
        ap = {f"p{i}": {x for x in "abcd" if g.random() < .4} for i in range(6)}
        couvre = lambda s: set().union(*(ap[x] for x in s)) >= set("abcd")  # noqa: B023, E731
        attendu = [list(s) for n in range(1, 5) for s in combinations(ap, n) if couvre(s) and not any(couvre(set(s) - {x}) for x in s)]
        assert minimales(ap, set("abcd")) == (attendu, True)
    assert minimales({f"p{i:03d}": {"abcd"[i % 4]} for i in range(80)}, set("abcd"))[1] is False      # 160 000 répartitions : liste tronquée, et dite telle


@pytest.mark.parametrize("fin, debut2, relation", [("07:25", "07:25", "changement_possible"), ("07:26", "07:25", "desaccord"), ("07:24", "07:25", "changement_possible")])
def test_m15_periodes_bout_a_bout(client, fin, debut2, relation):
    r, a, b2 = m15.porte(client, h1="07:00", un={"fin": m15.J + fin}, h2=(debut2, "07:40"))
    f = r["code"]
    m15.qualifier(client, f, a, b2)
    s = client.op("M15.3", {"etats": [{"assertion": a, "etat": "fermée"}, {"assertion": b2, "etat": "ouverte"}]}, f)["sections"]["3"]["sortie"]
    assert s["paires"][0]["relation"] == relation
    assert [c["entre"] for c in s["changements"]] == ([] if relation == "desaccord" else [[f"{m15.J}{fin}:00", f"{m15.J}{debut2}:00"]])


def test_m23_orientation_et_luminaires(lieu):  # noqa: F811
    f = scene(lieu, [ecran("1,80")])
    lieu.op("M23.4", {}, f, statut=409)
    lampe = lambda n, x, z: {"nom": n, "x": x, "y": 0, "z": z, "motif": "plan du hall", "hypothese": True}  # noqa: E731
    r = lieu.op("M23.4", {"angles": [{"nom": n, "direction": v, "demi_largeur": "1/2", "motif": "témoin tourné"} for n, v in (("face", [1, 0, 0]), ("côté", [0, 1, 0]))],
                          "luminaires": [lampe("derrière l'écran", 0, "1,60"), lampe("plafond", 9, 3)]}, f)
    s = r["sections"]["4"]["sortie"]
    assert [(a["nom"], a["dans_le_champ"]) for a in s["angles"]] == [("face", True), ("côté", False)] and any("orientation" in a for a in r["alertes"])
    assert [(x["nom"], x["eclaire_directement"], x["bloquants"]) for x in s["luminaires"]] == [("derrière l'écran", "bloque", ["écran"]), ("plafond", "libre", [])]
    lieu.op("M23.4", {"luminaires": [{**lampe("x", 0, 1), "hypothese": False}]}, f, statut=422)
    assert {"Orientations essayées", "Éclairage direct de la cible"} <= {v["titre"] for v in lieu.get(f"/fiches/{f}")["vues"]}
