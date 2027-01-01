"""Rien n'est coupé en silence : ce qui structure passe d'abord, le reste se répartit, et chaque absent est nommé au plan comme à l'agent."""
import json
import uuid

import pytest

from backend.agents import partage
from backend.domain.contexte import Ctx
from backend.storage import depot
from backend.storage.base import transaction
from backend.storage.models import Case

from .outils import Observateur, lancer, run, vider


@pytest.mark.parametrize("codes,attendu", [
    (["A001", "A002", "A003", "A005"], ["A001 à A003", "A005"]), (["H01", "H02"], ["H01, H02"]), (["M20-01", "M20-02", "M20-03", "M21-01"], ["M20-01 à M20-03", "M21-01"]), ([], [])])
def test_plages(codes, attendu):
    assert partage.plages(reversed(codes)) == attendu and partage.codes_de(attendu) == codes


def registre(c, *, assertions=0, hypotheses=0, tests=0, journal=False):
    """Écrit un registre inventé en une fois. La dernière hypothèse s'appuie sur les dernières assertions."""
    with transaction() as db:
        ctx = Ctx(db, db.get(Case, uuid.UUID(c.case)), None, "responsable")
        aa = [depot.creer(ctx, "A", {"enonce": f"Relevé inventé numéro {i}.", "nature": "observation", "citation": "S001@1:l1", "extrait": "La barque part à 21 h 07."}, deps=["S001@1:l1"], journal=journal).code for i in range(assertions)]
        hh = [depot.creer(ctx, "H", {"question": "Question d'essai ?", "proposition": f"Explication inventée {i}"}, etat="ouverte", deps=aa[-3:] if i == hypotheses - 1 else [], journal=journal).code
              for i in range(hypotheses)]
        tt = [depot.creer(ctx, "T", {"hypotheses": hh[:2], "question": "Annexe ?", "critere_lecture": "lecture", "si_favorable": "a", "si_defavorable": "b", "si_inexploitable": "c"}, journal=journal).code
              for _ in range(tests)]
    return aa, hh, tt


@pytest.fixture
def dossier(client):
    client.importer("a.txt", "La barque part à 21 h 07.\n", droit="autorise")
    return client


def recus(requetes, role):
    return [[o["code"] for o in q["donnees"]["objets"]] for q in requetes if q["contrat"]["role_id"] == role]


def test_registre_long_chaque_role_garde_hypotheses_et_tests(dossier):
    c = dossier
    aa, hh, tt = registre(c, assertions=400, hypotheses=8, tests=12)
    with Observateur() as vu:
        r = lancer(c, "/AUDIT_COMPLET", modules=["M39", "M41", "M49", "M51"], concurrence=4)
        vider()
    for role in ("R12", "R13", "R15", "R16"):
        lots = recus(vu.requetes, role)
        assert lots, role
        for lot in lots:
            assert set(hh) <= set(lot) and set(tt) <= set(lot) and len(lot) <= partage.OBJETS_MAX, role
        assert len(lots) == 4 and {x for lot in lots for x in lot} >= set(aa), role   # 400 assertions en quatre parties, aucune perdue
        assert aa[-1] in lots[0], role                                             # l'appui d'une hypothèse passe avant les autres
    q = next(q for q in vu.requetes if q["contrat"]["role_id"] == "R12")
    assert q["contrat"]["elements_dans_une_autre_partie"]["A"]["nombre"] > 0 and "elements_laisses_de_cote" not in q["contrat"]
    assert r["plan"]["laisses_de_cote"] == []


def test_une_sequence_par_hypothese_sans_limite(dossier):
    _, hh, _ = registre(dossier, assertions=200, hypotheses=8)
    with Observateur() as vu:
        r = lancer(dossier, "/RECONSTITUER", modules=["M38"], concurrence=4)
        vider()
    qs = [q for q in vu.requetes if q["contrat"]["role_id"] == "R11"]
    assert sorted(q["contrat"]["question"].split(" : ")[0] for q in qs) == [f"Séquence de {h}" for h in hh]
    derniere = next(q for q in qs if hh[-1] in q["contrat"]["question"])
    assert {"A198", "A199", "A200"} <= {o["code"] for o in derniere["donnees"]["objets"]}
    # Chaque séquence tient en une tâche : ce qui n'y entre pas est nommé, au plan et dans la requête.
    absents = derniere["contrat"]["elements_laisses_de_cote"]["A"]
    recues = {o["code"] for o in derniere["donnees"]["objets"]}
    assert absents["nombre"] == 200 - len([x for x in recues if x[0] == "A"]) and not recues & set(partage.codes_de(absents["codes"]))
    assert {x["tache"] for x in r["plan"]["laisses_de_cote"]} == {t["code"] for t in r["liste"] if t["role"] == "R11"}
    assert any("Laissé de côté" in a for a in r["plan"]["avertissements"])


def test_au_dela_de_quatre_parties_le_reste_est_nomme(dossier, monkeypatch):
    monkeypatch.setattr(partage, "OBJETS_MAX", 12)
    registre(dossier, assertions=60, hypotheses=2)
    r = lancer(dossier, "/HYPOTHESES", modules=["M37"], demarrer=False)
    x = next(x for x in r["plan"]["laisses_de_cote"] if x["categorie"] == "A")
    assert x["nombre"] == 60 - 4 * 10 and len(partage.codes_de(x["codes"])) == x["nombre"]


def test_un_lecteur_sans_droit_n_apprend_pas_les_codes(dossier, compte, monkeypatch):
    c = dossier
    monkeypatch.setattr(partage, "OBJETS_MAX", 12)
    registre(c, assertions=60, hypotheses=2)
    r = lancer(c, "/HYPOTHESES", modules=["M37"], demarrer=False)
    u = compte()
    c.envoyer("PUT", "/members", {"login": u.login, "role": "analyste"})
    u.case = c.case
    assert run(u, r["code"])["plan"]["laisses_de_cote"]
    c.post("/sources/S001/droits", {"restreinte_a": [c.login], "motif": "essai"})
    d = run(u, r["code"])
    assert d["plan"]["laisses_de_cote"] == [] and "A0" not in json.dumps(d["plan"])
