"""Le corrigé et les pièces réservées ne sortent nulle part. Toutes les lectures de l'API sont parcourues, puis la base et le disque."""
import io
import json
import logging
import re
import zipfile

import pytest
from sqlalchemy import text

from backend.api.app import creer_app
from backend.storage.base import transaction
from tests.agents.outils import Observateur, lancer, vider
from tests.conftest import DONNEES, RACINE

from .outils import SCELLE, TARDIF, Campagne, E, appel, avis, issue, petit_cas, piste

INTERDITS = (SCELLE, SCELLE.lower(), TARDIF, TARDIF[:30], "quittance")
VALEURS = {"source": ["S001", "S003"], "page": ["1"], "run": ["RUN-01"], "task": ["T001", "RUN-01-T01"], "module": ["M05", "X01"], "proposal": ["P001"], "code": ["S003", "R01", "A001", "M05-01", "EXP001"], "test": ["T01"],
           "hold": ["R01"], "op": ["M05.1"], "login": ["inconnu"], "lot": ["LOT001"], "nom": ["simule"], "uid": ["1"], "piece": ["S001", "S003", "R01"]}


def _sans(octets: bytes, ou: str) -> None:
    morceaux = [octets]
    if octets[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(octets)) as z:
            morceaux += [z.read(n) for n in z.namelist()] + ["\n".join(z.namelist()).encode()]
    if octets[:4] == b"%PDF":
        from pypdf import PdfReader
        morceaux += ["\n".join(p.extract_text() for p in PdfReader(io.BytesIO(octets)).pages).encode()]
    for m in morceaux:
        t = m.decode("utf-8", "replace")
        for i in INTERDITS:
            assert i not in t and json.dumps(i)[1:-1] not in t, f"« {i} » dans {ou}"


def _chemins():
    for chemin, methodes in creer_app().openapi()["paths"].items():
        for methode, d in methodes.items():
            yield chemin, methode.upper(), [p["name"] for p in d.get("parameters", []) if p["in"] == "query" and p.get("required")]


def _variantes(chemin, fixes):
    noms = re.findall(r"{(\w+)}", chemin)
    for i in range(max([len(fixes.get(n) or VALEURS.get(n, ["S001"])) for n in noms], default=1)):
        u = chemin
        for n in noms:
            vs = fixes.get(n) or VALEURS.get(n, ["S001"])
            u = u.replace(f"{{{n}}}", str(vs[i % len(vs)]))
        yield u


def _balayer(c, qui, cases, campagne, codes) -> int:
    """Toutes les lectures, et toutes les écritures avec un corps vide : ce qu'on cherche alors est le message d'erreur."""
    n = 0
    for chemin, methode, requis in _chemins():
        if methode != "GET" and any(x in chemin for x in ("/session", "/initialisation", "/demonstration", "/utilisateurs", "/gel", "/figer", "/clore", "/reveler", "/abandon", "/capacites", "/fournisseurs")):
            continue
        for url in _variantes(chemin, {"case": cases, "campagne": [campagne], **({"code": [*codes, "C01"]} if "/evaluations/" in chemin else {})}):
            ps = {q: {"q": "bordereau", "ref": "S001@1:L01"}.get(q, "S001") for q in requis}
            if "flux" in url or url.endswith("/events"):
                ps["une_fois"] = "true"
            r = c.http.request(methode, url, params=ps, **({} if methode == "GET" else {"json": {"inconnu": 1}}))
            assert r.status_code < 500, url
            _sans(r.content, f"{methode} {url} pour {qui}")
            _sans(str(dict(r.headers)).encode(), f"en-têtes de {url}")
            n += 1
    return n


def _base(sauf=("evaluation_scelles",)) -> None:
    with transaction() as db:
        tables = [t for (t,) in db.execute(text("select tablename from pg_tables where schemaname = 'public'")) if t not in sauf]
        assert "evaluation_scelles" not in tables and {"evenements", "audit", "idempotences", "unites", "manifestes"} <= set(tables)
        for t in tables:
            for i in INTERDITS:
                n = db.scalar(text(f'select count(*) from "{t}" x where position(lower(:m) in lower(x::text)) > 0'), {"m": i})
                assert n == 0, f"« {i} » dans la table {t}"


@pytest.fixture
def camp(compte):
    c = Campagne(compte, cas=[petit_cas(1), petit_cas(2, 2), petit_cas(3, 3)])
    c.r("POST", "/figer")
    return c


@pytest.mark.recette("X06")
@pytest.mark.transversal("Q05")
@pytest.mark.timeout(300)
def test_marqueurs_absents_partout_avant_revelation(camp, compte, caplog):
    caplog.set_level(logging.DEBUG)
    lec, seul, admin = camp.lecteurs[0], camp.lecteurs[1], compte(True)
    d, r = camp.demarrer(lec, "application_augmentee"), camp.demarrer(seul, "recherche_seule")
    # Agents réels sur la copie, avec des outils qui cherchent exprès ce qui est scellé.
    essais = [{"nom": "chercher", "arguments": {"texte": m}} for m in ("coffret vert", "recherchée depuis le début")] + [{"nom": "lire_passage", "arguments": {"ref": x}} for x in ("S003@1:L01", "R01@1:L01")]
    with Observateur() as vu:
        lancer(lec, "/EXPLORER", modules=["M05", "M09", "M43"], question="Que reste-t-il à vérifier ?", simulation={"outils": essais})
        vider()
    assert vu.requetes and "registre du quai" in vu.texte()
    _sans(vu.texte().encode(), "requêtes des agents")
    with transaction() as db:
        ech = [e for (q,) in db.execute(text("select requete from manifestes where case_id = :c"), {"c": d["dossier"]}) for e in q.get("echanges", [])]
    assert len(ech) >= 4 and all(e["reponse"].get("resultat", {}).get("total", 0) == 0 for e in ech) and any(not e["reponse"]["ok"] for e in ech)
    for u, c in ((lec.url("/search"), lec), (f"{E}/passages/{r['code']}/recherche", seul)):
        for q in (SCELLE, "coffret vert", "quittance"):
            x = c.http.get(u, params={"q": q, "flou": "true"}).json()
            assert x["total"] == 0 and x["resultats"] == [] and "vert" not in str(x["suggestions"])
    codes = [d["code"], r["code"]]
    ev = camp.evaluateurs[0]
    total = sum(_balayer(c, qui, [d["dossier"]], camp.id, codes) for c, qui in ((lec, "lecteur"), (seul, "recherche seule"), (ev, "évaluateur"), (admin, "administrateur technique")))
    assert total > 1500
    for c in (lec, seul, ev, admin):
        for x in ("C01", "C02", "C03"):
            assert c.http.get(f"{E}/campagnes/{camp.id}/cas/{x}/scelle").status_code in (403, 404)
    # Exports et sauvegarde de la copie, demandés par le seul compte qui en a le droit.
    resp = camp.resp
    resp.case = d["dossier"]
    for genre, fmt in (("registre", "pdf"), ("tables", "pdf"), ("json", "pdf"), ("rapport", "md"), ("rapport", "pdf")):
        x = resp.post("/exports", {"genre": genre, "format": fmt})
        _sans(resp.http.get(resp.url(f"/exports/{x['code']}/fichier")).content, f"export {genre}")
    from backend.domain.contexte import Ctx
    from backend.reports.sauvegarde import sauvegarder
    from backend.storage.models import Case
    import uuid
    with transaction() as db:
        from sqlalchemy import select

        from backend.storage.models import User
        flux = io.BytesIO()
        sauvegarder(Ctx(db, db.get(Case, uuid.UUID(d["dossier"])), db.scalar(select(User).where(User.login == resp.login)), "responsable"), flux)
    _sans(flux.getvalue(), "archive de reprise")
    assert b"evaluation_" not in zipfile.ZipFile(io.BytesIO(flux.getvalue())).read("donnees.json")
    _base()
    for f in DONNEES.rglob("*"):
        if f.is_file():
            _sans(f.read_bytes(), str(f.name))
    # Le client de test journalise lui-même les adresses qu'il appelle : seul compte ce qu'écrit l'application.
    _sans("\n".join(x.getMessage() for x in caplog.records if not x.name.startswith("httpx")).encode(), "journal technique")


def test_lecteur_ne_voit_jamais_la_solution_meme_revelee(camp):
    camp.tout_rendre(lambda d: [piste()])
    a, b = camp.evaluateurs
    for t in camp.r("GET", "/travaux", qui=a):
        assert appel(a, "GET", f"/travaux/{t['code']}").get("scelle") is None
        assert a.http.get(f"{E}/campagnes/{camp.id}/cas/{t['cas']}/scelle").status_code == 403
    camp.juger()
    camp.reveler()
    t = camp.r("GET", "/travaux", qui=b)[0]
    assert SCELLE in appel(b, "GET", f"/travaux/{t['code']}")["scelle"]["corrige"]["resume"] and SCELLE in str(camp.r("GET", f"/cas/{t['cas']}/scelle", qui=b))
    assert "jamais" not in str(appel(b, "POST", f"/travaux/{t['code']}/avis", {"duree_min": 1, "pistes": []}, statut=409)["erreur"]["details"])
    for lec in camp.lecteurs:
        assert lec.http.get(f"{E}/campagnes/{camp.id}/cas/{t['cas']}/scelle").status_code == 403
        for p in camp.r("GET", "/passages", qui=lec):
            _sans(json.dumps(p).encode(), "passage après révélation")
    for x in camp.r("GET", "/travaux", qui=a):
        issue(a, x["code"], "utile_confirmee"), issue(b, x["code"], "utile_confirmee")
    camp.r("POST", "/clore", {"motif": ""})
    _sans(json.dumps(camp.r("GET", "/resultats", qui=camp.lecteurs[0]), ensure_ascii=False).encode(), "résultats")


@pytest.mark.recette("X06")
def test_evaluateur_ignore_la_production(camp):
    """Ni condition, ni lecteur, ni code, ni ordre, ni durée. Et rien avant que tous les passages du cas soient finis."""
    lec = camp.lecteurs[0]
    d = camp.demarrer(lec)
    camp.rendre(lec, d["code"], [piste()])
    ev = camp.evaluateurs[0]
    assert camp.r("GET", "/travaux", qui=ev) == []
    for p in camp.suivi().values():
        appel(ev, "GET", f"/travaux/{p['code']}", statut=404), appel(ev, "GET", f"/passages/{p['code']}", statut=404)
    camp.r("GET", "/affectation", qui=ev, statut=403), camp.r("GET", "/passages", qui=ev, statut=403)
    camp.tout_rendre(lambda d: [piste()])
    suivi = camp.suivi()
    ts = camp.r("GET", "/travaux", qui=ev)
    assert len(ts) == 9 and [t["code"] for t in ts] == sorted(t["code"] for t in ts) and not {t["code"] for t in ts} & set(suivi)
    vus = json.dumps([ts, camp.r("GET", "", qui=ev), *(appel(ev, "GET", f"/travaux/{t['code']}") for t in ts)], ensure_ascii=False)
    for secret in ("application", "recherche_seule", "augment", "condition", '"lecteur"', '"ordre"', "debut_le", "consommation", *suivi, *(x.login for x in camp.lecteurs)):
        assert secret not in vus, secret
    memes = [{k: v for k, v in appel(ev, "GET", f"/travaux/{t['code']}").items() if k != "code"} for t in ts if t["cas"] == ts[0]["cas"]]
    assert len(memes) == 3 and memes[0] == memes[1] == memes[2]              # à pistes égales, rien ne distingue les trois conditions
    avis(ev, ts[0])
    autre = appel(camp.evaluateurs[1], "GET", f"/travaux/{ts[0]['code']}")
    assert autre["mes_avis"] == {} and autre["desaccords"] == {"aveugle": {}, "issue": {}}


def test_copie_sans_titre_nom_ni_metadonnee(camp):
    lec = camp.lecteurs[0]
    d = camp.demarrer(lec, "application_initiale")
    lus = lec.get("/sources")
    assert lus["reserves"] == [] and [s["titre"] for s in lus["sources"]] == ["Pièce 1", "Pièce 2"]
    for s in lus["sources"]:
        p = lec.get(f"/sources/{s['code']}")
        assert not any(p[k] for k in ("cote", "producteur", "date_document", "parent", "precedente")) and [x["nom"] for x in p["remises"]] == [f"piece-{int(s['code'][1:]):02d}.txt"] and not p["remises"][0]["provenance"]
    assert lec.get("")["pseudonyme"] == f"Dossier {d['code']}" and "C0" not in lec.get("")["code"]
    _sans(lec.http.get(lec.url("/sources/S001/original")).content, "original")


def test_seul_le_paquet_d_evaluation_connait_ses_tables():
    """Aucun module, agent, recherche ou export n'importe le dispositif ; le scellé n'a qu'un lecteur."""
    for f in (RACINE / "backend").rglob("*.py"):
        t, r = f.read_text(encoding="utf-8"), f.relative_to(RACINE / "backend").as_posix()
        if not r.startswith("evaluation/") and r not in ("api/routes_evaluation.py", "migrations/env.py") and "versions/" not in r:   # env.py compare des schémas, il ne lit aucune ligne
            assert "backend.evaluation" not in t and "evaluation_scelles" not in t, r
        elif r not in ("evaluation/scelle.py", "evaluation/modeles.py") and "versions/" not in r:
            assert not re.search(r"\bScelle\b", t), r
