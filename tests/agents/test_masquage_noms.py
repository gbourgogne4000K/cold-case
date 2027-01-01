"""Ce qui part vers un modèle ne porte ni un nom codé, ni un passage masqué, quelle que soit la façon dont il y est écrit."""
import json

import pytest

from backend.agents import contrat
from backend.agents.masquage import Masques
from tests.modules.outils import hypothese, objet

from .outils import Observateur, lancer, vider
from .test_claude_code import claude, detail, partir  # noqa: F401 - montage réemployé

NOM = {"code": "P-01", "valeur": "Jean Martelin"}


@pytest.mark.parametrize("graphie", ["Jean Martelin", "Jean\u00a0Martelin", "Jean  Martelin", "Jean-Martelin", "Jean\u2011Martelin", "JEAN MARTELIN", "MARTELIN Jean", "Martelin, Jean", "Jean\u202fMartelin", "jean mártelin"])
def test_toutes_les_graphies_d_un_nom(graphie):
    m = Masques([("Jean Martelin", "P-01")])
    assert m.texte(f"Vu : {graphie}, hier.") == "Vu : P-01, hier."


def test_un_nom_contenu_dans_un_mot_reste():
    m = Masques([("Jean Martelin", "P-01"), ("Lo", "P-02")])
    assert m.texte("Le lot de Jean Martelinet, et Jean.") == "Le lot de Jean Martelinet, et Jean."


def test_nom_compose_a_trois_mots():
    m = Masques([("Marie-Anne Le Goff", "P-01")])
    assert m.texte("Goff Marie-Anne Le ; Marie Anne LE GOFF").count("P-01") == 2


def _dossier(c):
    c.importer("a.txt", "Jean\u00a0Martelin est là.\nNuméro de dossier médical zone intime très privée.\n", droit="autorise")
    c.envoyer("PUT", "/correspondances", NOM)
    c.op("M02.3", {"masques": [{"ref": "S001@1:l2", "nature": "detail_intime"}]})
    return c


def test_question_et_branche(client):
    c = _dossier(client)
    with Observateur() as vu:
        lancer(c, modules=["M10"], branche="Martelin", question="NUMERO de dossier  médical zone intime très privée, et MARTELIN Jean ?")
        vider()
    assert vu.requetes
    t = json.dumps([[q["contrat"]["question"], q["contrat"]["branch"], q["donnees"]] for q in vu.requetes], ensure_ascii=False).lower()
    assert "martelin" not in t and "zone intime" not in t and "p-01" in t


def test_hypothese_tiree_d_un_passage_masque(client):
    c = _dossier(client)
    objet(c, "H", {"question": "Question ?", "proposition": "Le témoin avait la maladie OMEGA"}, etat="ouverte", deps=["S001@1:l2"])
    hypothese(c, "Le témoin est parti à pied")
    with Observateur() as vu:
        lancer(c, "/RECONSTITUER", modules=["M38"])
        vider()
    q = [x["contrat"]["question"] for x in vu.requetes if x["contrat"]["role_id"] == "R11"]
    assert len(q) == 2 and "OMEGA" not in json.dumps(vu.requetes, ensure_ascii=False)
    assert any("énoncé est masqué" in x for x in q) and any("parti à pied" in x for x in q)


def test_la_demande_de_correction_ne_rend_pas_le_nom(client, claude, monkeypatch):  # noqa: F811
    c = _dossier(client)
    c.envoyer("POST", "/sources/S001/droits", {"transmissible": True, "motif": "essai"})
    c.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": c.get("")["revision"]})

    def lire(*_, **__):
        raise contrat.SortieInvalide("hors_schema", "« Jean Martelin est partie » n'est pas dans S001.")
    monkeypatch.setattr(contrat, "lire", lire)
    claude.jouer({"proposer": None})
    code, _ = partir(c)
    vider()
    a = claude.appels()
    assert len(a) == 2 and "Martelin" not in json.dumps(a, ensure_ascii=False) and "P-01 est partie" in json.dumps(a[1], ensure_ascii=False)
    acces = detail(c, code)["acces"][0]
    assert "P-01 est partie" in acces["requete"]["echanges"][0]["correction"] and {"correction": True} in acces["fragments"]
