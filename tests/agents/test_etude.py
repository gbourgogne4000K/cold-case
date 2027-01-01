"""Une étude enchaînée : chaque étape lit ce que la précédente a déposé, rien n'entre au registre sans une personne, et rien n'est refait à l'approbation."""
import json
import uuid

import pytest
from sqlalchemy import func, select

from backend.agents import provisoire
from backend.modules import cadre
from backend.storage.base import transaction
from backend.storage.models import Objet, Provisoire

from .outils import Observateur, lancer, run, vider
from .test_claude_code import claude, partir  # noqa: F401 - montage réemployé

P = {"kind": "double", "status": "observation", "assumptions": [], "result_refs": [], "counterpoint": None, "next_test": None, "artefact": None, "suite_de": None, "remplace": None}


@pytest.fixture
def dossier(client):
    client.importer("a.txt", "La barque part à 21 h 07.\nLe quai est vide.\nUne lanterne brûle.\n", droit="autorise", transmissible=True)
    return client


def compte_objets(c):
    with transaction() as db:
        return dict(db.execute(select(Objet.categorie, func.count()).where(Objet.case_id == uuid.UUID(c.case)).group_by(Objet.categorie)).all())


def test_codes_reconnus():
    assert provisoire.codes_dans({"H5001": ["M37-5002", "S5001", "RAL5010", "A5001 et A012"]}) == {"H5001", "M37-5002", "A5001"}


def test_une_commande_de_la_lecture_a_la_synthese(dossier):
    c = dossier
    with Observateur() as vu:
        r = lancer(c, "/AUDIT_COMPLET", enchainer=True, concurrence=4)
        vider()
    d = run(c, r["code"])
    assert d["etat"] in ("termine", "partiel") and d["etape"].endswith("Synthèse")
    roles = [q["contrat"]["role_id"] for q in vu.requetes]
    assert set(roles) >= {f"R{i:02d}" for i in (1, 2, 3, 4, 5, 6, 11, 12, 13, 14, 16)} and roles.index("R16") > roles.index("R11") > roles.index("R04")
    # Le registre validé n'a rien reçu : ni objet, ni fiche, ni repère de numérotation.
    assert set(compte_objets(c)) <= {"J"}
    suite = next(q for q in vu.requetes if "M09.5" in q["contrat"]["operation_ids"])   # le rapprochement lit les fiches de la lecture
    recus = [*suite["donnees"]["objets"], *suite["donnees"]["fiches"]]
    assert {"M09-5001", "M09-5002", "M09-5003"} <= {x["code"] for x in recus} and all(x["statut"] == "provisoire, non relu" for x in recus)
    assert "elements_non_relus" in suite["contrat"]
    ps = c.get("/proposals", params={"limite": 200})["elements"]
    assert ps and {p["etat"] for p in ps} <= {"a_examiner", "invalide"}


def test_lectures_de_la_premiere_etape_toujours_cloisonnees(dossier):
    with Observateur() as vu:
        lancer(dossier, "/AUDIT_COMPLET", enchainer=True, concurrence=4)
        vider()
    premieres = [q for q in vu.requetes if q["contrat"]["role_id"] == "R14" or (q["contrat"]["role_id"] == "R03" and "M09.1" in q["contrat"]["operation_ids"])]
    assert premieres and all("objets" not in q["donnees"] and "elements_non_relus" not in q["contrat"] for q in premieres)


# --- Deux étapes écrites à la main : scénarios, puis séquences ----------------------------------------

def _sortie(props):
    return {"structured_output": {"outils": [], "sortie": {"schema_version": "1.0", "task_id": "AUTO", "outcome": "partial", "unresolved": ["reste"], "completed_operations": [], "pending_operations": [], "proposals": props}}}


def _m37():
    b = [("marche", "La barque part à l'heure"), ("retard", "La barque part plus tard")]
    e = [("M37.1", {"question": "Quand la barque part-elle ?", "proposition": b[0][1], "contraire": b[1][1], "objet": "barque", "lieu": "quai", "periode": "soir"}),
         ("M37.2", {"dimensions": [{"nom": "heure", "valeurs": ["juste", "retard"], "change_prediction": "registre"}]}),
         ("M37.3", {"branches": [{"nom": n, "proposition": p, "conditions": {"heure": [v]}} for (n, p), v in zip(b, ("juste", "retard"), strict=True)]}),
         ("M37.5", {"fiches": [{"branche": n, "argument": "compatible avec le passage", "objection": "horloge inconnue", "refutation": "registre contraire"} for n, _ in b]})]
    return [{**P, "operation_id": op, "statement": f"Essai {op}.", "source_spans": ["S001@1:l1"], "suite_de": i or None, "entree": json.dumps(x)} for i, (op, x) in enumerate(e)]


@pytest.fixture
def etude(dossier, claude):  # noqa: F811
    """Étude distante en deux étapes. La première dépose quatre propositions, dont deux hypothèses provisoires."""
    from sqlalchemy import update

    from backend.storage.models import Case
    with transaction() as db:
        db.execute(update(Case).where(Case.id == dossier.case).values(fictif=True))
    dossier.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": dossier.get("")["revision"]})
    claude.jouer(_sortie(_m37()), _sortie([]))
    dossier.claude = claude
    return dossier


def _partir(c, **accord):
    r = lancer(c, "/HYPOTHESES", modules=["M37", "M38"], fournisseur="claude_code", enchainer=True)
    a = c.get(f"/runs/{r['code']}/envoi")
    c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"], **accord})
    vider()
    return r["code"]


def test_accord_demande_a_chaque_etape(etude):
    c = etude
    code = _partir(c)
    d = run(c, code)
    assert len(c.claude.appels()) == 1 and d["accord_requis"] and d["etape"] == "2 sur 2, Séquences"
    attend = [t for t in d["liste"] if t["etat"] == "attente_entree"]
    assert [t["libelle"][-5:] for t in attend] == ["H5001", "H5002"]
    a = c.get(f"/runs/{code}/envoi")
    assert {x["tache"] for x in a["envois"]} == {t["code"] for t in attend} and "provisoire, non relu" in json.dumps(a, ensure_ascii=False)
    c.claude.jouer(_sortie([]))
    c.post(f"/runs/{code}/accord", {"empreinte": a["empreinte"]})
    vider()
    assert len(c.claude.appels()) == 3 and not run(c, code)["accord_requis"]


def test_accord_pour_toute_l_etude(etude):
    _partir(etude, etude=True)
    assert len(etude.claude.appels()) == 3   # une lecture, puis une séquence par hypothèse, sans nouvel accord


def test_piece_changee_l_accord_de_l_etude_ne_couvre_plus(etude, monkeypatch):
    from backend.agents import envoi
    monkeypatch.setattr(envoi, "accord_etude", lambda run, lot: False)
    _partir(etude, etude=True)
    assert len(etude.claude.appels()) == 1


def test_approuver_transforme_le_provisoire_sans_doublon(etude):
    c = etude
    sequence = {"initial": {"possede": ["barque"]}, "scenarios": [{"hypothese": h, "etapes": [{"action": "partir", "acteur": "passeur"}]} for h in ("H5001", "H5002")]}
    c.claude.jouer(_sortie(_m37()), _sortie([{**P, "operation_id": "M38.1", "statement": "Séquence d'essai.", "source_spans": ["S001@1:l1"], "entree": json.dumps(sequence)}]), _sortie([]))
    code = _partir(c, etude=True)
    ps = c.get("/proposals", params={"run": code, "limite": 100})["elements"]
    assert [t["motif"] for t in run(c, code)["liste"] if t["etat"] == "echoue"] == []
    assert [p["operation"] for p in ps] == ["M37.1", "M37.2", "M37.3", "M37.5", "M38.1"] and all(p["etat"] == "a_examiner" for p in ps), ps
    assert "H" not in compte_objets(c)
    suite = ps[-1]["code"]
    e = c.post(f"/proposals/{suite}/review", {"decision": "approuver"}, statut=409)["erreur"]
    assert ps[3]["code"] in e["message"]   # elle s'appuie sur des hypothèses que personne n'a validées
    for p in ps[:4]:
        c.post(f"/proposals/{p['code']}/review", {"decision": "approuver"})
    f = c.post(f"/proposals/{suite}/review", {"decision": "approuver"})["fiche"]
    assert [s["hypothese"] for s in f["sections"]["1"]["entree"]["scenarios"]] == ["H01", "H02"]
    n = compte_objets(c)
    assert n["H"] == 2 and n["MOD"] == 2   # les deux hypothèses et les deux fiches, une fois chacune
    with transaction() as db:
        reels = dict(db.execute(select(Provisoire.code, Provisoire.reel).where(Provisoire.case_id == uuid.UUID(c.case), Provisoire.cree)).all())
    assert reels["H5001"] == "H01" and reels["H5002"] == "H02" and reels["M37-5001"] == "M37-01"


def test_rejeter_rend_la_suite_impossible(etude):
    c = etude
    code = _partir(c)
    ps = c.get("/proposals", params={"run": code, "limite": 100})["elements"]
    c.post(f"/proposals/{ps[0]['code']}/review", {"decision": "rejeter", "motif": "hors sujet"})
    a = c.get(f"/runs/{code}/envoi")
    assert not a["envoyable"] and "écarté" in json.dumps(a["envois"][0]["refus"], ensure_ascii=False)


def test_toutes_les_operations_ont_une_etape():
    from backend.agents.planificateur import VAGUES, _vagues
    cadre.charger()
    ops = {m: [f"{m}.{k}" for k in range(1, 6)] for m in cadre.catalogue()}
    v = _vagues(ops)
    assert [n for n, _ in v] == [n for n, _ in VAGUES if n != "Couverture"] and sorted(o for _, x in v for os in x.values() for o in os) == sorted(o for os in ops.values() for o in os)


def test_une_etude_s_archive_et_se_reprend(etude):
    from tests.reports.test_archive_recue import archive, dans, restaurer
    c = etude
    code = _partir(c, etude=True)
    _, _, z = archive(c)
    n = dans(c, restaurer(c, z)["dossier"])
    ps = n.get("/proposals", params={"run": code, "limite": 100})["elements"]
    for p in ps[:4]:
        n.post(f"/proposals/{p['code']}/review", {"decision": "approuver"})
    assert compte_objets(n)["H"] == 2


def test_effacer_une_piece_efface_le_provisoire(etude):
    c = etude
    _partir(c, etude=True)
    c.post("/sources/S001/retrait", {"motif": "droit retiré"})
    c.post("/sources/S001/effacement", {"confirmation": "S001", "motif": "droit retiré"})
    with transaction() as db:
        assert db.scalar(select(func.count()).select_from(Provisoire).where(Provisoire.case_id == uuid.UUID(c.case))) == 0


def test_un_element_provisoire_porte_toutes_les_pieces_de_ses_appuis(etude):
    """H01 repose sur S002. Une proposition qui cite S001 et s'appuie sur H01 ne se montre pas à qui n'a que S001."""
    from backend.domain.contexte import Ctx
    from backend.storage.models import Case, Execution
    from tests.modules.outils import objet
    c = etude
    c.importer("b.txt", "Un carnet secret.\n", droit="autorise", transmissible=True)
    h = [objet(c, "H", {"question": "Question ?", "proposition": x}, etat="ouverte", deps=["S002@1:l1"]) for x in ("une", "deux")]
    sequence = {"initial": {"possede": ["barque"]}, "scenarios": [{"hypothese": x, "etapes": [{"action": "partir", "acteur": "passeur"}]} for x in h]}
    c.claude.jouer(_sortie([{**P, "operation_id": "M38.1", "statement": "Séquence d'essai.", "source_spans": ["S001@1:l1"], "entree": json.dumps(sequence)}]), _sortie([]))
    r = lancer(c, "/HYPOTHESES", modules=["M38"], fournisseur="claude_code", enchainer=True)
    a = c.get(f"/runs/{r['code']}/envoi")
    c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]})
    vider()
    with transaction() as db:
        cid = uuid.UUID(c.case)
        rid = db.scalar(select(Execution.id).where(Execution.case_id == cid, Execution.code == r["code"]))
        voir = lambda lot: [v.code for v in provisoire.vues(Ctx(db, db.get(Case, cid), None, "responsable", lot=lot), rid)]  # noqa: E731
        assert voir(frozenset({"S001", "S002"})) == ["M38-5001"] and voir(frozenset({"S001"})) == []
