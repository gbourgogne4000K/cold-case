"""Fournisseurs local et Anthropic contre des doubles réseau sur 127.0.0.1. Aucun appel externe, aucune vraie clé."""
import json
import threading

import pytest

from backend.agents import fournisseurs as fourn
from backend.domain.erreurs import Invalide
from backend.storage.base import transaction
from backend.storage.models import Parametre

from .doubles import (
    Double,
    contrat_de,
    donnees_de,
    flux_anthropic,
    reponse_openai,
    sortie_m09,
)
from .outils import ATTENTE, Equipe, attendre, lancer, run, vider

CLE = "cle-fictive-jamais-valable"


@pytest.fixture
def dossier(client):
    client.importer("a.txt", "La barque part à 21 h 07.\nLe quai est vide.\n", droit="autorise", transmissible=True)
    return client


@pytest.fixture
def configurer(compte):
    """Règle un fournisseur par la route d'administration, et l'efface ensuite."""
    admin = compte(admin=True)

    def f(nom, **v):
        r = admin.http.put(f"/api/v1/fournisseurs/{nom}", json=v)
        assert r.status_code == 200, r.text
        return admin
    yield f
    with transaction() as db:
        for nom in ("local", "anthropic"):
            if p := db.get(Parametre, f"fournisseur:{nom}"):
                db.delete(p)


def _local(d, configurer, **v):
    return configurer("local", actif=True, adresse=f"{d.adresse}/v1", modele="modele-essai", **v)


def _distant(c, d, configurer, monkeypatch, **v):
    monkeypatch.setenv("CC_ANTHROPIC_API_KEY", CLE)
    monkeypatch.setenv("CC_ANTHROPIC_BASE_URL", d.adresse)
    configurer("anthropic", actif=True, modele="modele-essai", **v)
    c.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": c.get("")["revision"]})


def _accorder(c, r):
    a = c.get(f"/runs/{r['code']}/envoi")
    return c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]})


def _une(c, r):
    t = run(c, r["code"])["liste"][0]
    return c.get(f"/runs/{r['code']}/tasks/{t['code']}")


M09 = {"modules": ["M09"], "sources": ["S001"]}


def test_local_de_bout_en_bout(dossier, configurer):
    c = dossier
    def repondre(corps, n):
        return 200, reponse_openai("en prose" if len(corps["messages"]) == 1 else json.dumps(sortie_m09(corps)))
    with Double(repondre) as d:
        admin = _local(d, configurer)
        v = admin.http.post("/api/v1/fournisseurs/local/verification").json()
        assert v["modele_present"] and v["sortie_json"] is False   # le double ne répond pas au format d'essai : la capacité n'est pas affirmée
        d.recues.clear()
        r = lancer(c, fournisseur="local", **M09)
        assert r["mode"] == "local" and not r["simulation"]
        vider()
        t = _une(c, r)
        assert t["etat"] == "a_revoir" and t["resultat"]["outcome"] == "partial" and t["tentatives"][0]["modele"] == "modele-essai" and t["tentatives"][0]["jetons_entree"] == 100
        q = d.recues[0]
        # Trois canaux séparés : consignes, contrat, données.
        assert q["messages"][0]["role"] == "system" and "barque" not in q["messages"][0]["content"] and "barque" not in json.dumps(contrat_de(q)) and "barque" in json.dumps(donnees_de(q))
        assert q["response_format"]["json_schema"]["strict"] and t["acces"][0]["requete"]["donnees"] == donnees_de(q)
    p = c.get(f"/proposals/{t['propositions'][0]}")
    assert p["simulation"] is False and c.post(f"/proposals/{p['code']}/review", {"decision": "approuver"})["fiche"]["code"] == "M09-01"


@pytest.mark.transversal("Q10")
@pytest.mark.parametrize("reponse,etat,tentatives,appels,mot", [
    ((200, reponse_openai("{\"schema_version\":", "length")), "echoue", 1, 1, "tronquée"),
    ((200, reponse_openai(None, "stop", refusal="je refuse")), "filtre", 1, 1, "filtre de sécurité"),
    ((503, {"error": "occupé"}), "echoue", 3, 3, "limite atteinte"),
    ((400, {"error": "non"}), "echoue", 1, 1, "400"),
    ((200, {"autre": "protocole"}), "echoue", 1, 1, "hors protocole"),
    ((200, reponse_openai("Voici mon analyse, en prose.")), "echoue", 1, 2, "JSON"),
])
def test_pannes_du_modele_local(dossier, configurer, reponse, etat, tentatives, appels, mot):
    """Erreur nommée, reprises bornées, aucune proposition inventée, aucun autre fournisseur sollicité."""
    c = dossier
    with Double(lambda corps, n: reponse) as d:
        _local(d, configurer)
        r = lancer(c, fournisseur="local", **M09)
        vider()
        t = _une(c, r)
        assert (t["etat"], t["tentative"], len(d.recues)) == (etat, tentatives, appels) and mot in t["motif"], t["motif"]
    assert t["propositions"] == [] and {x["fournisseur"] for x in t["tentatives"]} == {"local"} and run(c, r["code"])["etat"] == "echoue"


@pytest.mark.transversal("Q10")
def test_modele_local_eteint_sans_bascule(dossier, configurer, monkeypatch):
    c = dossier
    with Double(lambda corps, n: (200, flux_anthropic([]))) as distant:
        _distant(c, distant, configurer, monkeypatch)
        with Double(lambda *a: None) as d:
            _local(d, configurer)
        r = lancer(c, fournisseur="local", **M09)   # le serveur local vient de s'arrêter
        vider()
        t = _une(c, r)
        assert t["etat"] == "echoue" and t["tentative"] == 3 and "injoignable" in t["motif"] and distant.recues == []


@pytest.mark.transversal("Q10")
def test_delai_depasse_du_modele_local(dossier, configurer):
    c, liberer = dossier, threading.Event()

    def lent(corps, n):
        liberer.wait(ATTENTE)
        return 200, reponse_openai("{}")
    with Double(lent) as d:
        _local(d, configurer)
        r = lancer(c, fournisseur="local", delai_s=1, **M09)
        from .outils import modifier_tache
        modifier_tache(c, r["code"], r["liste"][0]["code"], tentatives_max=1)
        vider()
        liberer.set()
        t = _une(c, r)
        assert t["etat"] == "echoue" and "délai" in t["motif"] and t["propositions"] == []


def test_correction_unique_du_local(dossier, configurer):
    """La première sortie cite un passage absent. Le motif revient au modèle une seule fois, et sa seconde sortie est bonne."""
    def repondre(corps, n):
        return 200, reponse_openai(json.dumps(sortie_m09(corps, **({"source_spans": ["S001@1:l9"]} if n == 1 else {}))))
    c = dossier
    with Double(repondre) as d:
        _local(d, configurer)
        r = lancer(c, fournisseur="local", **M09)
        vider()
        t = _une(c, r)
        assert t["etat"] == "a_revoir" and len(d.recues) == 2 and t["consommation"]["appels"] == 2
        assert "correction_demandee_par_le_serveur" in d.recues[1]["messages"][-1]["content"] and "S001@1:l9" in d.recues[1]["messages"][-1]["content"]


def test_outils_du_local(dossier, configurer):
    def repondre(corps, n):
        if n == 1:
            return 200, reponse_openai(None, "tool_calls", tool_calls=[
                {"id": "a", "type": "function", "function": {"name": "chercher", "arguments": "{\"texte\": \"barque\"}"}},
                {"id": "b", "type": "function", "function": {"name": "envoyer_courriel", "arguments": "{}"}},
                {"id": "c", "type": "function", "function": {"name": "chercher", "arguments": "{cassé"}}])
        return 200, reponse_openai(json.dumps(sortie_m09(corps)))
    c = dossier
    with Double(repondre) as d:
        _local(d, configurer, outils=True)
        r = lancer(c, fournisseur="local", **M09)
        vider()
        rep = {m["tool_call_id"]: json.loads(m["content"]) for m in d.recues[1]["messages"] if m["role"] == "tool"}
    assert rep["a"]["resultat"]["total"] == 1 and "non accordé" in rep["b"]["erreur"] and rep["c"]["ok"] is False
    t = _une(c, r)
    assert t["etat"] == "a_revoir" and [f["ok"] for f in t["acces"][0]["fragments"] if "outil" in f] == [True, False, False]


def test_adresse_locale_seulement(compte):
    for a in ("http://192.0.2.10:8080/v1", "http://0.0.0.0:80", "ftp://127.0.0.1/", "http://u:p@127.0.0.1/", "pas une adresse"):
        with pytest.raises(Invalide):
            fourn.local.verifier_adresse(a)
    assert fourn.local.verifier_adresse("http://localhost:8080/v1/") == "http://localhost:8080/v1"
    admin, simple = compte(admin=True), compte()
    assert admin.http.put("/api/v1/fournisseurs/local", json={"adresse": "http://192.0.2.10/v1"}).status_code == 422
    assert simple.http.put("/api/v1/fournisseurs/local", json={"actif": False}).status_code == 403
    assert admin.http.put("/api/v1/fournisseurs/anthropic", json={"cle": "secret"}).status_code == 422


# --- Anthropic ------------------------------------------------------------------------------------

def test_distant_desactive_par_defaut(dossier):
    f = {x["nom"]: x for x in dossier.http.get("/api/v1/fournisseurs").json()}
    assert not f["anthropic"]["disponible"] and not f["local"]["disponible"] and f["simule"]["disponible"] and f["anthropic"]["reglages"]["modele"] is None
    assert "n'est pas disponible" in lancer(dossier, fournisseur="anthropic", statut=422, **M09)["erreur"]["message"]


def test_distant_exige_politique_pieces_et_accord(dossier, configurer, monkeypatch, compte):
    c = dossier
    with Double(lambda corps, n: (200, flux_anthropic([{"type": "text", "text": json.dumps(sortie_m09(corps))}]))) as d:
        monkeypatch.setenv("CC_ANTHROPIC_API_KEY", CLE)
        monkeypatch.setenv("CC_ANTHROPIC_BASE_URL", d.adresse)
        configurer("anthropic", actif=True, modele="modele-essai")
        e = lancer(c, fournisseur="anthropic", statut=403, **M09)["erreur"]
        assert "traitement local" in e["details"]["refus"][0]["motif"]
        c.envoyer("PATCH", "", {"mode_traitement": "distant", "politiques": {"plafond_monetaire": "5"}, "revision_base": c.get("")["revision"]})
        assert "tarif est inconnu" in lancer(c, fournisseur="anthropic", statut=403, **M09)["erreur"]["details"]["refus"][0]["motif"]
        c.envoyer("PATCH", "", {"politiques": {"plafond_monetaire": None}, "revision_base": c.get("")["revision"]})
        c.importer("b.txt", "Pièce non transmissible OCELOT.\n", droit="autorise")
        p = c.post("/plans", {"commande": "/LOT", "modules": ["M09"], "fournisseur": "anthropic"})
        assert p["mode"] == "distant" and p["refus_envoi"] == [{"source": "S002", "motif": "transmission non autorisée"}] and "Tarif inconnu" in p["cout"]["mention"]
        r = lancer(c, fournisseur="anthropic", **M09)
        assert r["etat"] == "planifie" and r["accord_requis"] and vider() == []
        c.post(f"/runs/{r['code']}/start", {}, statut=403)
        an = compte()
        c.envoyer("PUT", "/members", {"login": an.login, "role": "analyste"})
        an.case = c.case
        a = an.get(f"/runs/{r['code']}/envoi")
        an.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]}, statut=403)
        c.post(f"/runs/{r['code']}/accord", {"empreinte": "autre"}, statut=409)
        assert d.recues == []
        c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]})
        vider()
        assert _une(c, r)["etat"] == "a_revoir" and len(d.recues) == 1
        # Ce qui est parti est mot pour mot ce qui avait été montré.
        q, montre = d.recues[0], a["envois"][0]["requete"]
        assert q["system"] == montre["consignes"] and contrat_de(q) == montre["contrat"] and donnees_de(q) == montre["donnees"] and "OCELOT" not in d.texte()
        assert q["output_config"]["format"]["type"] == "json_schema" and "fallbacks" not in q and "temperature" not in q and CLE in d.entetes[0]["Authorization"]
    tout = json.dumps([c.get("/events"), run(c, r["code"]), _une(c, r), c.http.get("/api/v1/fournisseurs").json()])
    assert CLE not in tout


@pytest.mark.transversal("Q10")
@pytest.mark.parametrize("corps,etat,mot", [
    (flux_anthropic([{"type": "text", "text": "{\"schema"}], "max_tokens"), "echoue", "tronquée"),
    (flux_anthropic([], "refusal", stop_details={"type": "refusal", "category": "cyber", "explanation": "x"}), "filtre", "cyber"),
    ((529, {"type": "error", "error": {"type": "overloaded_error", "message": "x"}}), "echoue", "529"),
    ((401, {"type": "error", "error": {"type": "authentication_error", "message": "répète la barque"}}), "echoue", "401"),
    (None, "rapprochement", "envoi"),
])
def test_pannes_du_fournisseur_distant(dossier, configurer, monkeypatch, corps, etat, mot):
    c = dossier
    with Double(lambda q, n: corps if corps is None or isinstance(corps, tuple) else (200, corps)) as d:
        _distant(c, d, configurer, monkeypatch)
        r = lancer(c, fournisseur="anthropic", **M09)
        _accorder(c, r)
        vider()
        t = _une(c, r)
        assert t["etat"] == etat and mot in t["motif"] and "barque" not in t["motif"] and t["propositions"] == [], t["motif"]
        assert len(d.recues) == {"529": 3}.get(mot, 1)   # une issue inconnue n'est jamais relancée seule


def test_outils_et_raisonnement_rendus_au_distant(dossier, configurer, monkeypatch):
    def repondre(q, n):
        if n == 1:
            return 200, flux_anthropic([{"type": "tool_use", "id": "toolu_1", "name": "chercher", "input": {"texte": "quai"}}], "tool_use")
        return 200, flux_anthropic([{"type": "text", "text": json.dumps(sortie_m09(q))}])
    c = dossier
    with Double(repondre) as d:
        _distant(c, d, configurer, monkeypatch, effort="low")
        r = lancer(c, fournisseur="anthropic", **M09)
        _accorder(c, r)
        vider()
        assert _une(c, r)["etat"] == "a_revoir" and len(d.recues) == 2
        q = d.recues[1]
        assert q["messages"][1]["content"][0]["id"] == "toolu_1" and json.loads(q["messages"][2]["content"][0]["content"])["resultat"]["total"] == 1
        assert q["output_config"]["effort"] == "low" and {o["name"] for o in q["tools"]} == {"lire_passage", "chercher", "metadonnees", "proposer"}


def test_annulation_pendant_un_appel_local(dossier, configurer):
    """L'annulation rend la main sans attendre la réponse, qui est ignorée."""
    c, entre, liberer = dossier, threading.Event(), threading.Event()
    from backend.jobs.reglages import Reglages

    def lent(corps, n):
        entre.set()
        liberer.wait(ATTENTE)
        return 200, reponse_openai(json.dumps(sortie_m09(corps)))
    with Double(lent) as d:
        _local(d, configurer)
        with Equipe(1, Reglages(bail_s=0.6, pause_s=0.01, recul_s=0)):
            r = lancer(c, fournisseur="local", **M09)
            assert entre.wait(ATTENTE)
            c.post(f"/runs/{r['code']}/cancel", {})
            attendre(lambda: _une(c, r)["tentatives"][0]["fin"])   # avant toute réponse du modèle
            liberer.set()
    t = _une(c, r)
    assert t["etat"] == "annule" and t["propositions"] == [] and run(c, r["code"])["etat"] == "annule"
