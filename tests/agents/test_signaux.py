"""M15 : un agent qui croit reconnaître l'affaire le dit sans la nommer, et le signal suit tout ce qui en vient. M16 : chaque ligne est remise, citée ou contrôlée."""
import json

import pytest

from backend.agents import contrat
from tests.modules.outils import objet

from .outils import Observateur, lancer, vider
from .test_claude_code import claude  # noqa: F401 - montage réemployé
from .test_etude import P, _m37, _partir, _sortie, dossier, etude  # noqa: F401 - montages réemployés


def _avec_signal(props, passages=("S001@1:l2",)):
    s = _sortie(props)
    s["structured_output"]["sortie"]["reconnaissance"] = {"passages": list(passages)}
    return s


def test_signal_sur_la_proposition_ce_qui_en_decoule_et_le_rapport(etude):  # noqa: F811
    c = etude
    sequence = {"initial": {"possede": ["barque"]}, "scenarios": [{"hypothese": h, "etapes": [{"action": "partir", "acteur": "passeur"}]} for h in ("H5001", "H5002")]}
    c.claude.jouer(_avec_signal(_m37()), _sortie([{**P, "operation_id": "M38.1", "statement": "Séquence d'essai.", "source_spans": ["S001@1:l1"], "entree": json.dumps(sequence)}]), _sortie([]))
    _partir(c, etude=True)
    s = c.get("/reconnaissance")
    assert s["signal"] and s["passages"] == ["S001@1:l2"] and len(s["propositions"]) == 5 and s["elements"] == []   # la séquence hérite du signal des hypothèses
    for p in s["propositions"]:
        c.post(f"/proposals/{p}/review", {"decision": "approuver"})
    derive = objet(c, "T", {"hypotheses": ["H01", "H02"], "question": "Registre ?", "critere_lecture": "lecture", "si_favorable": "a", "si_defavorable": "b", "si_inexploitable": "c"}, deps=["H01"])
    s = c.get("/reconnaissance")
    assert {"H01", "H02", "M37-01", "M38-01", derive} <= set(s["elements"])
    from backend.domain.contexte import Ctx
    from backend.reports import rapport
    from backend.storage.base import transaction
    from backend.storage.models import Case
    import uuid
    with transaction() as db:
        ctx = Ctx(db, db.get(Case, uuid.UUID(c.case)), None, "responsable")
        texte = " ".join(t for _, t in rapport.composer(ctx))
    assert "pensait reconnaître l'affaire" in texte and "H01" in texte and "S001@1:l2" in texte


def test_sans_signal_rien_ne_s_affiche(etude):  # noqa: F811
    _partir(etude)
    assert etude.get("/reconnaissance") == {"signal": False, "passages": [], "propositions": [], "elements": [], "phrase": None}


def test_le_signal_ne_garde_aucun_nom(etude):  # noqa: F811
    c = etude
    c.claude.jouer(_avec_signal(_m37(), ["l'affaire du Pont Rouge", "S001@1:l1"]), _sortie([]))
    _partir(c)
    assert c.get("/reconnaissance")["passages"] == ["S001@1:l1"] and "Pont Rouge" not in json.dumps(c.get("/proposals"), ensure_ascii=False)


def test_le_schema_demande_le_signal():
    s = contrat.schema_sortie()
    assert "reconnaissance" in s["required"] and s["additionalProperties"] is False


# --- M16 ---------------------------------------------------------------------------------------------

@pytest.fixture
def lu(client):
    client.importer("a.txt", "".join(f"Ligne inventée numéro {i}.\n" for i in range(1, 7)), droit="autorise")
    return client


def etats(c):
    (x,) = c.get("/lignes-couvertes", params={"source": "S001"})
    return {d["repere"]: d["etat"] for d in x["detail"]}, x


def test_chaque_ligne_a_son_vrai_etat(lu):
    """Le compte affiché est comparé à un relevé fait à la main : six lignes, dont une contrôlée, deux citées, deux remises sans suite, une jamais remise."""
    c = lu
    assert set(etats(c)[0].values()) == {"jamais_remise"}
    lancer(c, "/LOT", modules=["M09"], reperes={"S001": ["l1", "l2", "l3", "l4", "l5"]}, sources=["S001"], simulation={"desaccord": True})
    vider()
    ps = [p for p in c.get("/proposals", params={"limite": 100})["elements"] if p["operation"] == "M09.1"]
    cites = sorted({p["citations"][0].split(":")[1] for p in ps})
    c.post(f"/proposals/{ps[0]['code']}/review", {"decision": "approuver"})
    e, x = etats(c)
    attendu = {f"l{i}": "remise" for i in range(1, 6)} | {"l6": "jamais_remise"} | dict.fromkeys(cites, "citee") | {ps[0]["citations"][0].split(":")[1]: "controlee"}
    assert e == attendu
    assert (x["lignes"], x["remises"], x["citees"], x["controlees"]) == (6, 5, len(cites), 1) and x["jamais_citees"] == [r for r in e if r not in cites]


def test_plage_rejet_et_relecture_ciblee(lu):
    c = lu
    lancer(c, "/LOT", modules=["M09"], reperes={"S001": ["l1", "l2"]}, sources=["S001"])
    vider()
    for p in [p for p in c.get("/proposals", params={"limite": 100})["elements"] if p["operation"] == "M09.1" and p["citations"][0].endswith("l2")]:
        c.post(f"/proposals/{p['code']}/review", {"decision": "rejeter", "motif": "lecture fausse"})
    c.op("M09.1", {"citation": "S001@1:l4-l5"})
    e, x = etats(c)
    assert e["l2"] in ("remise", "citee") and e["l4"] == e["l5"] == "controlee" and e["l6"] == "jamais_remise"
    with Observateur() as vu:
        lancer(c, "/LOT", modules=["M09"], jamais_citees=True)
        vider()
    lues = {p["ref"].split(":")[1] for q in vu.requetes for p in q["donnees"]["passages"]}
    assert lues == set(x["jamais_citees"]) and "l6" in lues and "l4" not in lues


def test_un_lecteur_ne_voit_que_ses_pieces(lu, compte):
    c, u = lu, compte()
    c.envoyer("PUT", "/members", {"login": u.login, "role": "consultation"})
    u.case = c.case
    c.post("/sources/S001/droits", {"restreinte_a": [c.login], "motif": "essai"})
    assert u.get("/lignes-couvertes") == [] and u.get("/reconnaissance")["signal"] is False
