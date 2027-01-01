"""Chaque rôle reçoit ce que ses opérations exigent ; un dépôt juste n'est pas refusé pour une question d'ordre ou d'écriture."""
import ast
import inspect
import json
import re
import textwrap

import pytest

from backend.agents import besoins, contexte, contrat
from backend.agents.roles import proposable, registre, role_du_module
from backend.modules import cadre
from backend.storage.models import Execution, Tache
from tests.modules.outils import hypothese, objet

from .outils import Observateur, lancer, vider
from .test_claude_code import claude, detail, partir  # noqa: F401 - montage réemployé

cadre.charger()
OPS = sorted(o for o in cadre.OPERATIONS if o[0] == "M" and proposable(o))


# --- M4 : tout ce qu'une opération nomme est remis --------------------------------------------------

@pytest.mark.parametrize("op", OPS)
def test_le_role_recoit_ce_que_l_operation_exige(op):
    r = role_du_module(op[:3])
    cats, modules = besoins.recus(r, [op])
    exigees, fiches = besoins.exigences(op)
    assert exigees <= set(cats) and fiches <= set(modules)
    if r.cloisonne and besoins._propres(op)[0]:
        assert op in besoins.croisements(r, [op]), "une lecture cloisonnée ne reçoit pas le registre : cette opération se fait à part"


@pytest.mark.parametrize("op", OPS)
def test_le_schema_annonce_toutes_les_categories_lues(op):
    """Le code de l'opération demande un objet d'une catégorie : un champ de l'entrée l'annonce, ou la fiche l'a créé elle-même."""
    f = cadre.OPERATIONS[op].fonction
    arbre, lues = ast.parse(textwrap.dedent(inspect.getsource(f))), set()
    for n in ast.walk(arbre):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "objet" and len(n.args) == 2:
            lues |= {x.value for x in ast.walk(n.args[1]) if isinstance(x, ast.Constant) and re.fullmatch("[A-Z]+", str(x.value))}
    crees = set(re.findall(r"""creer\(\s*(?:op\.ctx,\s*)?["']([A-Z]+)["']""", inspect.getsource(inspect.getmodule(f))))
    implicites = {"M40.1": {"G"}}   # la famille se lit dans l'assertion choisie, personne ne la nomme
    assert lues - crees - implicites.get(op, set()) - besoins.exigences(op)[0] == set()


def _tache(c, role, ops, codes, **parametres):
    """Contexte réel d'une tâche dont le lot nomme des éléments du registre, dans une transaction annulée."""
    from .test_agents import _contexte
    db, ctx, _ = _contexte(c)
    from backend.storage import depot
    lot = [{"source": "S001", "rev": 1, "reperes": None}, *({"objet": x, "rev": depot.objet(ctx, x).objet.rev} for x in codes)]
    t = Tache(case_id=ctx.case.id, code="APERCU", role=role, branche="base", operations=list(ops), lot=lot, parametres=parametres, case_revision=ctx.case.revision, cle_logique="x", appels_max=1, delai_s=60)
    ctx.lot, ctx._visibles = frozenset({"S001"}), None
    return db, ctx, contexte.construire(ctx, t, Execution(code="APERCU"))


def _valider(c, role, props, codes=(), **parametres):
    ops = sorted({p["operation_id"] for p in props})
    db, ctx, x = _tache(c, role, ops, codes, **parametres)
    try:
        brut = json.dumps({"schema_version": "1.0", "task_id": "APERCU", "outcome": "partial", "unresolved": ["essai"], "proposals": [{"status": "observation", "statement": "Relevé d'essai.", "source_spans": ["S001@1:l1"], **p} for p in props]})
        return contrat.valider(ctx, x, ops, contrat.lire(brut, x, ops), {}), x
    finally:
        db.rollback()
        db.close()


@pytest.fixture
def dossier(client):
    client.importer("a.txt", "La barque part à 21 h 07.\nLe quai est vide.\nUne lanterne brûle.\n", droit="autorise", transmissible=True)
    return client


def test_r08_remplit_m28_et_r16_cite_un_calcul_et_une_personne(dossier):
    c = dossier
    hypothese(c, "Départ à l'heure"), hypothese(c, "Départ retardé")
    m28 = {"trace": "registre du quai", "sous_hypotheses": [{"hypothese": h, "attendue": True, "mecanisme": "inscription au départ", "sans_trace_si": "registre absent"} for h in ("H01", "H02")]}
    vs, _ = _valider(c, "R08", [{"operation_id": "M28.1", "entree": m28}], ["H01", "H02"])
    assert vs[0].erreurs == []
    calc = objet(c, "CALC", {"moteur": "fenetre", "version": "1.0", "parametres": {}, "resultat": {"verdict": "compatible"}})
    ent = objet(c, "ENT", {"libelle": "P-07"})
    m51 = [{"operation_id": "M51.1", "entree": {"propositions": [{"texte": "Le départ tient dans la fenêtre calculée.", "marque": "Calcul", "appuis": [calc], "objection": "horloge non contrôlée"}], "rivale": "H02",
                                                "desaccord": "l'heure de départ"}},
           {"operation_id": "M51.3", "suite_de": 1, "entree": {"attributions": [{"acte": "allumer la lanterne", "personne": ent}]}}]
    vs, x = _valider(c, "R16", m51, ["H01", "H02", calc, ent])
    assert [v.erreurs for v in vs] == [[], []]
    assert {calc, ent} <= {o["code"] for o in x.donnees["objets"]}


def test_r16_recoit_personnes_calculs_et_fiches_utiles(dossier):
    c = dossier
    objet(c, "CALC", {"moteur": "fenetre", "version": "1.0", "parametres": {}, "resultat": {}}), objet(c, "ENT", {"libelle": "P-07"})
    hypothese(c, "a"), hypothese(c, "b")
    c.op("M28.1", {"trace": "registre", "sous_hypotheses": [{"hypothese": h, "attendue": True, "mecanisme": "inscription", "sans_trace_si": "absent"} for h in ("H01", "H02")]})
    with Observateur() as vu:
        lancer(c, "/BILAN", modules=["M51"])
        vider()
    q = next(q for q in vu.requetes if q["contrat"]["role_id"] == "R16")
    assert {"CALC001", "ENT01", "H01"} <= {o["code"] for o in q["donnees"]["objets"]} and "M28-01" in {f["code"] for f in q["donnees"]["fiches"]}


def test_double_lecture_cloisonnee_puis_rapprochements_a_part(dossier):
    c = dossier
    objet(c, "E", {"libelle": "MARQUEUR départ", "origine": "2024-08-21T21:00+02:00", "min_s": "0", "max_s": "60"}), objet(c, "G", {"description": "carnet du quai", "origine": "S001@1:l1", "membres": ["S001@1:l1"], "justification": "première occurrence"})
    hypothese(c, "MARQUEUR hypothèse")
    with Observateur() as vu:
        r = lancer(c, "/LOT", nouvelle_lecture=True)
        vider()
    lectures = [q for q in vu.requetes if q["contrat"]["role_id"] in ("R03", "R14") and not {"M12.2", "M09.5"} & set(q["contrat"]["operation_ids"])]
    croise = [q for q in vu.requetes if q["contrat"]["role_id"] == "R03" and "M12.2" in q["contrat"]["operation_ids"]]
    assert len(croise) == 1 and {"E01", "E001", "G01"} & {o["code"] for o in croise[0]["donnees"]["objets"]}
    assert lectures and all("objets" not in q["donnees"] and "fiches" not in q["donnees"] and "MARQUEUR" not in json.dumps(q, ensure_ascii=False) for q in lectures)
    ts = {t["code"]: t for t in r["liste"]}
    t = next(t for t in ts.values() if "rapprochements" in t["libelle"])
    assert any(ts[p["tache"]]["role"] == "R03" for p in t["parents"])


# --- M5 : ordre, écriture des pièces, correction partielle ------------------------------------------

def _chaine_m09(suites):
    return [{"operation_id": "M09.1", "entree": {"citation": "S001@1:l1"}},
            {"operation_id": "M09.2", "suite_de": suites[0], "entree": {"propositions": [{"enonce": "Une barque part à 21 h 07."}]}},
            {"operation_id": "M09.3", "suite_de": suites[1], "entree": {"codages": [{"rang": 1, "nature": "observation"}]}}]


def test_deux_suites_de_la_meme_proposition(dossier):
    """.2 et .3 disent toutes deux « suite de .1 ». Le serveur rétablit l'ordre, et la relecture suivra la vraie chaîne."""
    vs, _ = _valider(dossier, "R03", _chaine_m09((1, 1)))
    assert [v.erreurs for v in vs] == [[], [], []] and [v.proposition.suite_de for v in vs] == [None, 1, 2]


def test_ordre_ecrit_sans_importance(dossier):
    un, deux, trois = _chaine_m09((1, 1))
    vs, _ = _valider(dossier, "R03", [{**trois, "suite_de": 3}, {**deux, "suite_de": 3}, un])
    assert [v.erreurs for v in vs] == [[], [], []] and [v.proposition.suite_de for v in vs] == [2, 3, None]


def test_suite_impossible_refusee_sans_boucle(dossier):
    un, deux, _ = _chaine_m09((1, 1))
    vs, _ = _valider(dossier, "R03", [{**un, "suite_de": 2}, {**deux, "suite_de": 1}, {**deux, "suite_de": 9}])
    assert "suite_de" in vs[0].erreurs[0] and "Dépend" in vs[1].erreurs[0] and "suite_de" in vs[2].erreurs[0]


def test_une_piece_ecrite_avec_sa_revision(dossier):
    e = {"sources": ["S001@1"], "reperes": {"S001@1": ["l1"]}, "question": "Que dit chaque passage ?"}
    vs, _ = _valider(dossier, "R14", [{"operation_id": "M43.1", "entree": e}])
    assert vs[0].erreurs == [] and vs[0].proposition.entree["sources"] == ["S001"] and list(vs[0].proposition.entree["reperes"]) == ["S001"]
    vs, _ = _valider(dossier, "R14", [{"operation_id": "M43.1", "entree": {**e, "sources": ["S001@9"]}}])
    assert "révision 1" in vs[0].erreurs[0]


def test_le_code_de_lecture_avec_revision_est_traduit():
    x = contexte.Contexte(registre()["R14"], {}, {}, [], {"K001": "S004"})
    assert x.reel({"K001@1": ["K001@1", "K001", "K001@1:l2"]}) == {"S004@1": ["S004@1", "S004", "S004@1:l2"]}


def _m09(i, citation):
    return {"kind": "double", "operation_id": "M09.1", "status": "observation", "statement": f"Relevé {i}.", "source_spans": [citation], "assumptions": [], "result_refs": [], "counterpoint": None, "next_test": None,
            "entree": json.dumps({"citation": citation}), "artefact": None, "suite_de": None}


def _rendu(props, **kw):
    return {"structured_output": {"outils": [], "sortie": {"schema_version": "1.0", "task_id": "TA001", "outcome": "partial", "unresolved": ["reste"], "completed_operations": [], "pending_operations": [], "proposals": props, **kw}}}


@pytest.fixture
def distant(dossier, claude):  # noqa: F811
    from sqlalchemy import update

    from backend.storage.base import transaction
    from backend.storage.models import Case
    with transaction() as db:
        db.execute(update(Case).where(Case.id == dossier.case).values(fictif=True))
    dossier.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": dossier.get("")["revision"]})
    return dossier


@pytest.mark.parametrize("reponse", ["une", "toutes", "illisible", "tronquee"])
def test_une_fautive_sur_vingt_n_en_perd_aucune_autre(distant, claude, reponse):  # noqa: F811
    props = [_m09(i, "S001@1:l99" if i == 7 else f"S001@1:l{1 + i % 3}") for i in range(1, 21)]
    juste = _m09(7, "S001@1:l2")
    suite = {"une": _rendu([{**juste, "remplace": 7}]), "toutes": _rendu([*props[:6], juste, *props[7:]]), "illisible": {"structured_output": {"outils": [], "sortie": None}}, "tronquee": {"stop_reason": "max_tokens"}}[reponse]
    claude.jouer(_rendu(props), suite)
    code, _ = partir(distant)
    vider()
    ps = distant.get("/proposals", params={"limite": 100})["elements"]
    bonnes = [p for p in ps if p["etat"] == "a_examiner"]
    assert detail(distant, code)["etat"] == "a_revoir" and len(ps) == 20 and len(bonnes) == (20 if reponse in ("une", "toutes") else 19)
    demande = next(x["correction_demandee"] for x in claude.appels()[1]["entree"] if "correction_demandee" in x)
    assert "Proposition 7 (M09.1)" in demande and "19 proposition(s) valide(s)" in demande and "Proposition 6" not in demande and "remplace" in demande


# --- M6 : la forme attendue est annoncée, et la question ouverte acceptée ---------------------------

@pytest.mark.parametrize("op", OPS)
def test_chaque_champ_de_reference_annonce_son_code(op):
    s = besoins.schema(op)
    for chemin, a, _ in besoins._champs(s, s.get("$defs", {})):
        if cats := besoins._categories(a):
            assert besoins.EXEMPLES[cats[0]] in a["description"], chemin


def test_une_phrase_a_la_place_d_un_code(dossier):
    c = dossier
    hypothese(c, "a")
    e = {"propositions": [{"texte": "Le départ est consigné au registre.", "marque": "Pièce", "appuis": ["S001@1:l1"], "objection": "aucune"}], "rivale": "La barque serait partie plus tard", "desaccord": "l'heure"}
    vs, _ = _valider(c, "R16", [{"operation_id": "M51.1", "entree": e}], ["H01"])
    assert "rivale : code attendu, par exemple H04" in vs[0].erreurs[0]
    vs, _ = _valider(c, "R16", [{"operation_id": "M51.1", "entree": {**e, "rivale": "H01"}}], ["H01"])
    assert vs[0].erreurs == []


def test_un_element_coupe_se_dit_un_element_interdit_non(dossier):
    c = dossier
    hypothese(c, "a"), hypothese(c, "b")
    e = {"trace": "registre", "sous_hypotheses": [{"hypothese": h, "attendue": True, "mecanisme": "inscription", "sans_trace_si": "absent"} for h in ("H01", "H02")]}
    vs, _ = _valider(c, "R08", [{"operation_id": "M28.1", "entree": e}], ["H01"], absents={"omis": {"H": ["H02"]}})
    assert "laissé de côté faute de place" in vs[0].erreurs[0] and "H02" in vs[0].erreurs[0]
    vs, _ = _valider(c, "R08", [{"operation_id": "M28.1", "entree": e}], ["H01"])
    assert vs[0].erreurs == ["Élément absent du lot : H02."]


@pytest.mark.parametrize("q,attendu", [
    ("Comment en avez-vous eu connaissance ?", False), ("Depuis quand le savez-vous, et par qui l'avez-vous appris ?", False), ("Qu'avez-vous entendu ensuite ?", False),
    ("Avez-vous vu une arme ?", True), ("Racontez ce moment. Avez-vous vu une arme ?", True), ("Comment l'avez-vous su ? Aviez-vous peur ?", True), ("Est-ce que la porte était ouverte ?", True)])
def test_questions_ouvertes_et_fermees(q, attendu):
    from backend.modules.m48_questions import fermee
    assert fermee(q) is attendu
