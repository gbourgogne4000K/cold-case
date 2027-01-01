"""Relire des centaines de propositions : pages justes sous les droits du lecteur, fiches lues ensemble, et un seul geste pour les relevés simples."""
import json
import re
import time
import uuid

import pytest
from sqlalchemy import event, func, select

from backend.agents import examen, revue
from backend.domain.contexte import Ctx
from backend.storage import depot
from backend.storage.base import transaction
from backend.storage.models import (
    Audit,
    Case,
    Execution,
    Objet,
    Proposition,
    Provisoire,
    Revision,
    Tache,
    User,
)

from .outils import lancer, run, vider
from .test_claude_code import claude  # noqa: F401 - montage réemployé

CHAINE = [("M09.1", {"citation": "{ref}"}), ("M09.2", {"propositions": [{"enonce": "La barque part"}]}), ("M09.3", {"codages": [{"rang": 1, "nature": "observation"}]}),
          ("M09.4", {"attributs": [{"rang": 1, "polarite": "affirmative", "certitude": "ferme"}]}), ("M09.5", {"famille": None})]


@pytest.fixture
def dossier(client):
    for i in (1, 2, 3):
        client.importer(f"p{i}.txt", f"Ligne une de la pièce {i}.\nLigne deux de la pièce {i}.\nLigne trois.\n", droit="autorise")
    return client


def membre(c, compte, role="relecteur"):
    m = compte()
    c.envoyer("PUT", "/members", {"login": m.login, "role": role})
    m.case = c.case
    return m


def marquer(c, automate=True):
    """Le compte est tenu par une IA, ou ne l'est plus."""
    with transaction() as db:
        db.scalar(select(User).where(User.login == c.login)).automate = automate


def poser(c, taches: list[dict]) -> list[list[str]]:
    """Dépose des propositions inventées. Une tâche : {"lot": [pièces ou objets], "props": [{op, entree, spans, suite_de, ...}]}."""
    cid, res = uuid.UUID(c.case), []
    with transaction() as db:
        n = db.scalar(select(func.count()).select_from(Proposition).where(Proposition.case_id == cid))
        r = Execution(case_id=cid, code=depot.prochain_code(db, cid, "RUN-", Execution, Execution.code), commande="/LOT", etat="actif", plan={"perimetre": {"sources": []}}, case_revision=1)
        db.add(r)
        db.flush()
        for i, t in enumerate(taches, 1):
            x = Tache(case_id=cid, run_id=r.id, code=f"TA{i:03d}", role=t.get("role", "R03"), operations=[], lot=[{"source": s, "rev": 1, "reperes": None} if s[0] == "S" else {"objet": s, "rev": 1} for s in t["lot"]],
                      etat="a_revoir", case_revision=1, cle_logique="x", resultat={"outcome": "completed"})
            db.add(x)
            db.flush()
            codes = []
            for rang, p in enumerate(t["props"], 1):
                n += 1
                spans = p.get("spans", [f"{t['lot'][0]}@1:l1"])
                db.add(Proposition(case_id=cid, code=f"P{n:03d}", tache_id=x.id, rang=rang, role=x.role, operation=p["op"], case_revision=1, etat=p.get("etat", "a_examiner"), entree=p.get("entree", {}),
                                   contenu={"kind": "essai", "status": p.get("status", "observation"), "statement": p.get("enonce", f"Essai {n}."), "source_spans": spans, "assumptions": [], "result_refs": [],
                                            "counterpoint": None, "next_test": None, "artefact": p.get("artefact"), "suite_de": p.get("suite_de"), "fiche_rev": None, "exploratoire": False, **p.get("plus", {})}))
                codes.append(f"P{n:03d}")
            res.append(codes)
    return res


def chaine(ref: str, n: int = 5, debut: int = 0) -> list[dict]:
    """Une fiche M09 lue d'un passage, en n propositions qui se suivent."""
    return [{"op": op, "entree": json.loads(json.dumps(e).replace("{ref}", ref)), "spans": [ref], "suite_de": debut + i if i else None} for i, (op, e) in enumerate(CHAINE[:n])]


def groupes(c, **q):
    return c.get("/proposals/groupes", params=q)


def codes_de(page):
    return [[p["code"] for p in g["propositions"]] for g in page["groupes"]]


def etats(c, codes):
    return [c.get(f"/proposals/{x}")["etat"] for x in codes]


def _reference(ctx: Ctx) -> set[str]:
    """Ce que doit cacher `revue.caches`, écrit sans chercher la vitesse."""
    masques, res = depot.codes_masques(ctx), set()
    for p, t in ctx.db.execute(select(Proposition, Tache).outerjoin(Tache, Tache.id == Proposition.tache_id).where(Proposition.case_id == ctx.case.id)):
        cites = set(re.findall(r"(S\d+)[@:]", json.dumps([p.contenu["source_spans"], p.entree])))
        lot = {x.get("source") or x.get("objet") for x in t.lot} if t else set()
        if (cites | lot) & masques:
            res.add(p.code)
    return res


# --- Pages et droits --------------------------------------------------------------------------------

@pytest.mark.transversal("Q06")
def test_page_juste_quand_des_propositions_sont_cachees(dossier, compte):
    c, lecteur = dossier, membre(dossier, compte)
    poser(c, [{"lot": [f"S00{i % 3 + 1}"], "props": [{"op": "M05.1"}, {"op": "M05.3"}]} for i in range(12)]
          + [{"lot": ["S002"], "props": [{"op": "M09.1", "spans": ["S001@1:l1"]}, {"op": "M09.1", "entree": {"citation": "S001@1:l2"}}, {"op": "M09.1", "entree": {"citation": "S002@1:l2"}}]}])
    c.post("/sources/S001/droits", {"restreinte_a": [c.login], "motif": "accès nominatif"})
    with transaction() as db:
        ctx = Ctx(db, db.get(Case, uuid.UUID(c.case)), db.scalar(select(User).where(User.login == lecteur.login)), "relecteur")
        caches = revue.caches(ctx)
        assert caches == _reference(ctx) and len(caches) == 8 + 2
    vues, total = [], None
    for depuis in range(0, 40, 5):
        r = lecteur.get("/proposals", params={"depuis": depuis, "limite": 5})
        total = total or r["total"]
        assert r["total"] == total == 17 and len(r["elements"]) == min(5, max(0, 17 - depuis))
        vues += [p["code"] for p in r["elements"]]
    assert len(vues) == len(set(vues)) == 17 and not set(vues) & caches
    assert c.get("/proposals")["total"] == 27
    g = [x for d in range(0, 17, 4) for x in groupes(lecteur, rubrique="releves", depuis=d, limite=4)["groupes"]]
    assert sorted(p["code"] for x in g for p in x["propositions"]) == sorted(vues) and "pièce 1" not in json.dumps(g) and "S001" not in json.dumps(g)
    assert sum(groupes(lecteur)["rubriques"].values()) == 17


def test_codes_au_dela_de_mille_dans_l_ordre(dossier):
    poser(dossier, [{"lot": ["S001"], "props": [{"op": "M05.1"}] * 200}] * 5 + [{"lot": ["S001"], "props": [{"op": "M05.1"}] * 5}])
    assert [p["code"] for p in dossier.get("/proposals", params={"depuis": 998, "limite": 4})["elements"]] == ["P999", "P1000", "P1001", "P1002"]


def test_perime_en_page_comme_au_detail(dossier):
    """La page le calcule en une fois, le détail élément par élément : même réponse."""
    c = dossier
    a = c.op("M09.1", {"citation": "S001@1:l1"})["code"]
    for k, e in (("M09.2", {"propositions": [{"enonce": "Essai"}]}), ("M09.3", {"codages": [{"rang": 1, "nature": "observation"}]}), ("M09.4", {"attributs": [{"rang": 1, "polarite": "affirmative", "certitude": "ferme"}]}), ("M09.5", {})):
        c.op(k, e, a)
    poser(c, [{"lot": ["S001"], "props": chaine("S001@1:l1")}, {"lot": ["S002", "A001"], "props": [{"op": "M10.1", "entree": {"mentions": ["A001"]}}, {"op": "M05.1"}]}])
    with transaction() as db:
        db.scalar(select(Objet).where(Objet.case_id == uuid.UUID(c.case), Objet.code == "A001")).rev = 2
    page = {p["code"]: p["perime"] for p in c.get("/proposals")["elements"]}
    assert list(page.values()).count(True) == 1 and page == {x: c.get(f"/proposals/{x}")["perime"] for x in page}


# --- Groupes ----------------------------------------------------------------------------------------

def test_une_fiche_se_lit_ensemble_avec_son_passage(dossier):
    c = dossier
    (a, b) = poser(c, [{"lot": ["S002"], "props": [*chaine("S002@1:l2"), *chaine("S002@1:l1", debut=5)]}, {"lot": ["S001"], "props": chaine("S001@1:l1-l2", 3)}])
    r = groupes(c)
    assert r["rubrique"] == "releves" and r["total"] == 3 and r["rubriques"]["releves"] == 13
    assert codes_de(r) == [b, a[5:], a[:5]]   # par pièce, puis dans l'ordre du texte
    g = r["groupes"]
    assert [x["piece"]["code"] for x in g] == ["S001", "S002", "S002"] and g[0]["piece"]["titre"]
    assert g[0]["passages"] == [{"ref": "S001@1:l1-l2", "texte": "Ligne une de la pièce 1.\nLigne deux de la pièce 1.", "coupe": False}]
    assert g[1]["acceptables"] == a[5:9]   # le rattachement M09.5 reste à décider seul
    assert g[1]["propositions"][1]["attend"] == [a[5]]
    assert g[1]["propositions"][3]["entree"]["attributs"][0]["certitude"] == "ferme" and "entree" not in g[1]["propositions"][4]   # ce qui sera enregistré se lit avant d'accepter


def test_conclusions_puis_ecarts_puis_releves(dossier):
    ps = poser(dossier, [{"lot": ["S001"], "props": [{"op": "M09.1"}, {"op": "M16.1"}, {"op": "M37.1"}, {"op": "M51.1"}, {"op": "M19.1"}, {"op": "M42.1"}]}])[0]
    r = groupes(dossier)
    assert r["rubrique"] == "conclusions" and codes_de(r) == [[ps[3]], [ps[2]], [ps[5]]] and not any(g["acceptables"] for g in r["groupes"])
    assert list(r["rubriques"]) == ["conclusions", "ecarts", "analyses", "releves"] and list(r["rubriques"].values()) == [3, 1, 1, 1]
    assert codes_de(groupes(dossier, rubrique="ecarts")) == [[ps[1]]]
    dossier.post(f"/proposals/{ps[1]}/review", {"decision": "rejeter", "motif": "hors sujet"})
    assert groupes(dossier, rubrique="ecarts")["rubrique"] == "conclusions"   # vidée : on reprend au plus important


def test_retrouver_la_page_d_une_proposition(dossier):
    ps = poser(dossier, [{"lot": ["S001"], "props": [{"op": "M05.1"}] * 30 + [{"op": "M51.1"}]}])[0]
    r = groupes(dossier, autour=ps[27], limite=10)
    assert r["depuis"] == 20 and [ps[27]] in codes_de(r)
    assert groupes(dossier, autour=ps[30], limite=10)["rubrique"] == "conclusions"
    assert groupes(dossier, autour="P999", limite=10)["rubrique"] == "conclusions"   # inconnue ou cachée : la première page, sans rien dire


def test_ouvrir_la_file_compte_comme_avoir_lu(dossier, compte):
    """Montrer le texte d'une pièce à une personne, c'est l'exposer : les relectures indépendantes en dépendent."""
    from backend.storage.models import Exposition
    poser(dossier, [{"lot": ["S001"], "props": chaine("S001@1:l1")}])
    lecteur = membre(dossier, compte)
    groupes(lecteur)
    with transaction() as db:
        qui = str(db.scalar(select(User.id).where(User.login == lecteur.login)))
        assert db.scalar(select(func.count()).select_from(Exposition).where(Exposition.case_id == uuid.UUID(dossier.case), Exposition.lecteur == qui)) == 1


def test_signal_de_reconnaissance_rendu(dossier, compte):
    """Un repère vers une pièce que le lecteur ne voit pas ne passe pas par ce chemin."""
    c, lecteur = dossier, membre(dossier, compte)
    a, b = poser(c, [{"lot": ["S001"], "props": [{"op": "M09.1", "plus": {"reconnaissance": {"passages": ["S001@1:l1", "S002@1:l1"], "directe": False}}}, {"op": "M09.1"}]}])[0]
    c.post("/sources/S002/droits", {"restreinte_a": [c.login], "motif": "accès nominatif"})
    assert lecteur.get(f"/proposals/{a}")["reconnaissance"] == {"directe": False, "passages": ["S001@1:l1"]} and lecteur.get(f"/proposals/{b}")["reconnaissance"] is None


# --- Accepter un groupe -----------------------------------------------------------------------------

def accepter(c, codes, statut=200, **kw):
    return c.post("/proposals/acceptation", {"codes": codes}, statut=statut, **kw)


def test_accepter_un_groupe_de_releves(dossier, compte):
    c = dossier
    (a, b) = poser(c, [{"lot": ["S001"], "props": chaine("S001@1:l1")}, {"lot": ["S002"], "props": chaine("S002@1:l1")}])
    rel = membre(c, compte)
    voulu = [*reversed(a[:4]), *b[:4]]   # l'ordre demandé n'a pas d'importance
    r = accepter(rel, voulu, cle="g1")
    assert r == accepter(rel, voulu, cle="g1")
    assert sorted(x["proposition"] for x in r["acceptees"]) == sorted(voulu) and r["non_acceptees"] == []
    assert {x["fiche"] for x in r["acceptees"]} == {"M09-01", "M09-02"} and etats(c, [a[4], b[4]]) == ["a_examiner"] * 2 and c.get("/assertions")["total"] == 0
    with transaction() as db:   # une décision par proposition, au nom de la personne
        cid = uuid.UUID(c.case)
        qui = db.scalar(select(User.id).where(User.login == rel.login))
        ps = list(db.scalars(select(Proposition).where(Proposition.case_id == cid, Proposition.code.in_(voulu))))
        assert all(p.etat == "approuvee" and p.revu_par == qui and p.revu_le and "8 relevés" in p.motif_revue for p in ps)
        assert set(db.scalars(select(Audit.objet).where(Audit.case_id == cid, Audit.action == "revue_approuver"))) == set(voulu)
        rs = list(db.scalars(select(Revision.motif).join(Objet, Objet.id == Revision.objet_id).where(Objet.case_id == cid, Objet.code == "M09-01")))
        assert len(rs) == 4 and all(any(x in m for m in rs) for x in a[:4])
    suite = poser(c, [{"lot": ["S003"], "props": chaine("S003@1:l1", 1)}])[0]
    assert codes_de(groupes(c)) == [suite, [a[4]], [b[4]]]   # ce qui s'accepte ensemble reste devant
    assert c.post(f"/proposals/{a[4]}/review", {"decision": "approuver"})["fiche"]["code"] == "M09-01"


def test_liste_blanche_petite_et_sans_analyse():
    assert examen.RELEVES == {"M05.1", "M05.3", "M05.4", "M07.1", "M07.5", "M09.1", "M09.2", "M09.3", "M09.4"}


@pytest.mark.parametrize("op", ["M05.2", "M05.5", "M07.2", "M08.2", "M09.5", "M10.3", "M16.1", "M37.1", "M39.1", "M51.3", "M52.1"])
def test_le_serveur_refuse_un_groupe_qui_contient_autre_chose(dossier, op):
    ps = poser(dossier, [{"lot": ["S001"], "props": [*chaine("S001@1:l1", 2), {"op": op}]}])[0]
    e = accepter(dossier, ps, 422)["erreur"]
    assert ps[2] in e["message"] and e["details"]["propositions"] == [ps[2]] and etats(dossier, ps) == ["a_examiner"] * 3


@pytest.mark.parametrize("statut", ["speculation", "deduction", "unverified"])
def test_une_supposition_n_est_pas_un_releve(dossier, statut):
    ps = poser(dossier, [{"lot": ["S001"], "props": [{**chaine("S001@1:l1", 1)[0], "status": statut}]}])[0]
    accepter(dossier, ps, 422)
    assert groupes(dossier)["groupes"][0]["acceptables"] == []


@pytest.mark.transversal("Q06")
def test_qui_peut_accepter(dossier, compte):
    c = dossier
    (a, b) = poser(c, [{"lot": ["S001"], "props": chaine("S001@1:l1", 2)}, {"lot": ["S002"], "props": chaine("S002@1:l1", 2)}])
    accepter(membre(c, compte, "analyste"), a, 403)
    robot = membre(c, compte, "analyste")
    marquer(robot)
    accepter(robot, a, 403)
    rel = membre(c, compte)
    c.post("/sources/S001/droits", {"restreinte_a": [c.login], "motif": "accès nominatif"})
    e = accepter(rel, [*b, *a], 404)["erreur"]
    assert "S001" not in json.dumps(e) and etats(c, [*a, *b]) == ["a_examiner"] * 4   # rien n'est accepté à moitié


def test_s_arrete_proprement(dossier):
    """Une entrée qui ne s'exécute pas arrête sa fiche, pas les autres, et chaque refus a son motif."""
    c = dossier
    faux = chaine("S001@1:l1", 4)
    faux[1]["entree"] = {"propositions": [{"enonce": "Autre chose", "fragment": "mots absents du passage"}]}
    (a, b) = poser(c, [{"lot": ["S001"], "props": faux}, {"lot": ["S002"], "props": chaine("S002@1:l1", 3)}])
    c.post(f"/proposals/{b[0]}/review", {"decision": "approuver"})
    r = accepter(c, [*a, *b])
    assert [x["proposition"] for x in r["acceptees"]] == [a[0], b[1], b[2]]
    non = {x["proposition"]: x["motif"] for x in r["non_acceptees"]}
    assert set(non) == {*a[1:], b[0]} and "déjà" in non[b[0]] and a[1] in non[a[2]] and a[2] in non[a[3]]
    assert etats(c, a) == ["approuvee"] + ["a_examiner"] * 3
    r = accepter(c, [a[2]])
    assert r["acceptees"] == [] and a[1] in r["non_acceptees"][0]["motif"]   # dépendance restée hors du groupe


def test_piece_changee_entre_temps(dossier):
    c = dossier
    a = poser(c, [{"lot": ["S001"], "props": chaine("S001@1:l1", 2)}])[0]
    with transaction() as db:
        from backend.storage.models import Source
        db.scalar(select(Source).where(Source.case_id == uuid.UUID(c.case), Source.code == "S001")).transcription_rev = 2
    assert groupes(c)["groupes"][0]["acceptables"] == []
    r = accepter(c, a)
    assert r["acceptees"] == [] and "chang" in r["non_acceptees"][0]["motif"] and etats(c, a) == ["perimee", "a_examiner"] and c.get(f"/proposals/{a[1]}")["perime"]


def provisoires(c):
    """Deux tâches d'une étude : la seconde continue la fiche que la première créerait."""
    (a, b) = poser(c, [{"lot": ["S001"], "props": chaine("S001@1:l1", 1)}, {"lot": ["S001"], "props": [{**chaine("S001@1:l1")[1], "suite_de": None, "artefact": "M09-5001"}]}])
    with transaction() as db:
        cid = uuid.UUID(c.case)
        p = db.scalar(select(Proposition).where(Proposition.case_id == cid, Proposition.code == a[0]))
        db.add(Provisoire(case_id=cid, run_id=db.scalar(select(Execution.id).where(Execution.case_id == cid)), proposition_id=p.id, code="M09-5001", categorie="MOD", module="M09", cree=True,
                          contenu={"donnees": {"sections": {}}, "etat": "realisee", "titre": "Assertions tirées de S001@1:l1", "rev": 1, "appuis": [], "sources": ["S001@1:l1"]}))
    return a[0], b[0]


def test_appui_provisoire_suit_l_ordre(dossier):
    a, b = provisoires(dossier)
    assert codes_de(groupes(dossier)) == [[a, b]]   # une seule fiche, même partagée entre deux tâches
    assert accepter(dossier, [b])["non_acceptees"][0]["motif"].count(a) == 1
    r = accepter(dossier, [b, a])
    assert [(x["proposition"], x["fiche"]) for x in r["acceptees"]] == [(a, "M09-01"), (b, "M09-01")]


def test_appui_provisoire_ecarte(dossier):
    a, b = provisoires(dossier)
    dossier.post(f"/proposals/{a}/review", {"decision": "rejeter", "motif": "hors sujet"})
    r = accepter(dossier, [b])
    assert r["acceptees"] == [] and "écarté" in r["non_acceptees"][0]["motif"]


@pytest.mark.transversal("Q06")
def test_un_code_provisoire_mene_a_sa_proposition(dossier, compte):
    c, lecteur = dossier, membre(dossier, compte)
    a, _ = provisoires(c)
    r = lecteur.get("/provisoires/M09-5001")
    assert r["proposition"]["code"] == a and r["reel"] is None and r["passages"][0]["texte"].startswith("Ligne une")
    c.post(f"/proposals/{a}/review", {"decision": "approuver"})
    assert c.get("/provisoires/M09-5001")["reel"] == "M09-01"
    c.get("/provisoires/M09-5002", statut=404)
    c.post("/sources/S001/droits", {"restreinte_a": [c.login], "motif": "accès nominatif"})
    lecteur.get("/provisoires/M09-5001", statut=404)


# --- Volume -----------------------------------------------------------------------------------------

def test_cinq_mille_propositions(dossier, compte):
    """Toutes atteignables, et une page de cent sous la demi-seconde, y compris pour un lecteur qui n'en voit qu'une partie."""
    c, lecteur = dossier, membre(dossier, compte)
    fiches = [f"S00{i % 3 + 1}" for i in range(1000)]
    poser(c, [{"lot": [s, *(f"A{k:03d}" for k in range(1, 100))], "props": [{**x, "enonce": "Énoncé inventé, assez long pour peser comme un vrai. " * 40} for k in range(20) for x in chaine(f"{s}@1:l1", debut=5 * k)]} for s in fiches[:50]])
    c.post("/sources/S001/droits", {"restreinte_a": [c.login], "motif": "accès nominatif"})
    from backend.config import config
    from backend.storage.base import moteur
    requetes = []
    event.listen(moteur(config().url_base), "before_cursor_execute", compter := lambda *a: requetes.append(a[2]))
    try:
        for qui, n in ((c, 5000), (lecteur, 3300)):
            for chemin, params in (("/proposals", {"limite": 100, "depuis": 2000}), ("/proposals/groupes", {"limite": 20, "depuis": 400}), ("/proposals/P2550", {})):
                mesures = []
                for _ in range(3):
                    requetes.clear()
                    t = time.perf_counter()
                    r = qui.get(chemin, params=params)
                    mesures.append(time.perf_counter() - t)
                print(f"{chemin} {n} : {min(mesures):.3f} s, {len(requetes)} requêtes")
                assert min(mesures) < 0.5 and len(requetes) < 40, (chemin, mesures, len(requetes))
                if "rubriques" in r:
                    assert r["rubriques"]["releves"] == n and sum(len(g["propositions"]) for g in r["groupes"]) == 100
                elif "total" in r:
                    assert r["total"] == n and len(r["elements"]) == 100
    finally:
        event.remove(moteur(config().url_base), "before_cursor_execute", compter)


# --- Exécutions -------------------------------------------------------------------------------------

def test_execution_lancee_par_une_ia(dossier, compte):
    robot = membre(dossier, compte, "analyste")
    marquer(robot)
    a = lancer(robot, modules=["M09"])["code"]
    b = lancer(dossier, modules=["M05"])["code"]
    assert [run(dossier, x)["lance_par_ia"] for x in (a, b)] == [True, False]
    marquer(robot, False)   # le compte change de main : ce qui a été lancé avant garde sa mention
    assert {r["code"]: r["lance_par_ia"] for r in dossier.get("/runs")} == {a: True, b: False}


def test_l_accord_relance_lui_meme(client, claude, monkeypatch):  # noqa: F811
    """Après un envoi refusé, l'accord suffit : un second geste « reprendre » n'aurait plus rien à faire."""
    from backend.agents import envoi
    client.importer("a.txt", "La barque part à 21 h 07.\n", droit="autorise", transmissible=True)
    client.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": client.get("")["revision"]})
    claude.jouer({"proposer": None})
    r = lancer(client, modules=["M09"], sources=["S001"], fournisseur="claude_code")["code"]
    donner = lambda: client.post(f"/runs/{r}/accord", {"empreinte": client.get(f"/runs/{r}/envoi")["empreinte"]})  # noqa: E731
    with monkeypatch.context() as m:
        m.setattr(envoi, "controler_depart", lambda *a: (_ for _ in ()).throw(envoi.Interdit("Le contenu à envoyer diffère de celui qui a été accordé.")))
        donner()
        vider()
    assert run(client, r)["liste"][0]["etat"] == "attente_entree"
    donner()
    assert run(client, r)["liste"][0]["etat"] == "pret"
    client.post(f"/runs/{r}/resume", {"branche": None}, statut=409)
    vider()
    assert run(client, r)["liste"][0]["etat"] == "a_revoir"
