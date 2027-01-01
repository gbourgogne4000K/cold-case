"""Un dossier réel ne part pas tant qu'un nom probable n'a pas été codé ou déclaré sans donnée personnelle. Noms inventés, double de Claude."""
import json
import uuid

import pytest
from sqlalchemy import select, update

from backend.agents import outils
from backend.storage.base import transaction
from backend.storage.models import Audit, Case, Evenement, Idempotence, Tache

from .outils import lancer, run, vider
from .test_claude_code import M09, claude, detail  # noqa: F401 - montage réemployé

NOMS = ["Solange Ferrandoux", "Yannig Trevalec", "Mathurin Delcroze", "Huguette Sabourdy", "Aurélien Castagnède", "Salif Ouedraogo", "Nadia El Mansouri", "Lorenzo Marchetti", "Zbigniew Wojcik", "Thi Hoa Nguyen"]
PHRASES = ["{} a vu la barque.", "Le quai était vide, selon {}.", "On a croisé M. {} à 21 h 07.", "Interrogé, {} ne dit rien.", "La clé de {} manque.",
           "Le sac appartient à {}.", "« {} dormait », lit-on.", "La porte fut fermée par {}.", "{} nie.", "Puis {} est sorti."]


def reel(c, **v):
    with transaction() as db:
        db.execute(update(Case).where(Case.id == uuid.UUID(c.case)).values(fictif=False, mode_traitement="distant", **v))


@pytest.fixture
def dossier(client, claude):  # noqa: F811
    client.importer("a.txt", "\n".join(p.format(n) for p, n in zip(PHRASES, NOMS, strict=True)) + "\n", droit="autorise", transmissible=True)
    reel(client)
    return client


def apercu(c, r):
    return c.get(f"/runs/{r['code']}/envoi")


def tout_coder(c, noms=(*NOMS, "Bixente Etcheverry")):
    """Par la liste du dossier, comme l'écran. Elle compte aussi l'auteur des décisions du journal, que ces tâches ne transmettent pas."""
    return c.post("/termes/codes", {"groupes": [{"termes": [x["terme"]], "code": x["code_propose"]} for x in c.get("/termes")["a_traiter"] if x["terme"] in noms]})


@pytest.mark.transversal("Q05")
def test_dix_noms_puis_une_piece_de_plus(dossier, claude):  # noqa: F811
    c = dossier
    claude.jouer({"proposer": None})
    r = lancer(c, **M09)
    a = apercu(c, r)
    assert not a["envoyable"] and a["a_traiter"]["nombre"] == 10 and {x["terme"] for x in a["a_traiter"]["termes"]} == set(NOMS)
    x = next(x for x in a["a_traiter"]["termes"] if x["terme"] == "Salif Ouedraogo")
    assert x["passages"] == [{"ref": "S001@1:l6", "extrait": "Le sac appartient à Salif Ouedraogo."}] and x["genre"] == "nom"
    e = c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]}, statut=403)["erreur"]
    assert "10 noms" in json.dumps(e, ensure_ascii=False) and not any(n in json.dumps(e, ensure_ascii=False) for n in NOMS)
    assert vider() == [] and claude.appels() == []

    assert len(set(tout_coder(c)["codes"])) == 10
    a = apercu(c, r)
    assert a["envoyable"] and a["a_traiter"] == {"nombre": 0, "termes": []}
    c.post(f"/runs/{r['code']}/accord", {"empreinte": a["empreinte"]})
    vider()
    parti = json.dumps(claude.appels(), ensure_ascii=False)
    assert detail(c, r["code"])["etat"] == "a_revoir" and len(claude.appels()) == 1 and "P-1" in parti
    assert not any(m in parti for n in NOMS for m in n.split() if len(m) > 3)

    c.importer("b.txt", "La lampe était chez Bixente Etcheverry.\n", droit="autorise", transmissible=True)
    r = lancer(c, **{**M09, "sources": ["S001", "S002"]})
    a = apercu(c, r)
    assert not a["envoyable"] and [x["terme"] for x in a["a_traiter"]["termes"]] == ["Bixente Etcheverry"] and len(claude.appels()) == 1


def test_le_depart_reel_est_controle_lui_aussi(dossier, claude):  # noqa: F811
    """Accord donné, puis une déclaration est retirée avant le départ : rien ne part, et le motif lu par tous ne nomme personne."""
    c = dossier
    claude.jouer({"proposer": None})
    tout_coder(c, NOMS[:9])
    c.post("/termes/declarations", {"termes": [NOMS[9]]})
    r = lancer(c, **M09)
    c.post(f"/runs/{r['code']}/accord", {"empreinte": apercu(c, r)["empreinte"]})
    c.post("/termes/retour", {"termes": [NOMS[9]]})
    vider()
    t = detail(c, r["code"])
    assert claude.appels() == [] and t["etat"] == "attente_entree" and "1 nom" in t["motif"] and "Nguyen" not in json.dumps(run(c, r["code"]))


def test_dossier_fictif_et_fournisseur_local_non_bloques(client, claude):  # noqa: F811
    client.importer("a.txt", "Solange Ferrandoux a vu la barque.\n", droit="autorise", transmissible=True)
    client.envoyer("PATCH", "", {"mode_traitement": "distant", "revision_base": client.get("")["revision"]})
    a = apercu(client, lancer(client, **M09))
    assert a["envoyable"] and a["a_traiter"]["nombre"] == 0 and client.get("/termes")["fictif"]


@pytest.mark.parametrize("reponse,partie", [
    ({"ok": True, "resultat": {"locuteur": "Bixente Etcheverry"}}, False),
    ({"ok": False, "erreur": "La pièce de Bixente Etcheverry est absente."}, True),   # message du serveur : le nom est retiré
])
def test_reponse_d_outil_avec_un_nom_nouveau(client, claude, monkeypatch, reponse, partie):  # noqa: F811
    c = client
    c.importer("a.txt", "La barque part à 21 h 07.\nLe quai est vide.\n", droit="autorise", transmissible=True)
    reel(c)
    d = outils.OUTILS["metadonnees"]

    def rendre(*_):
        if reponse["ok"]:
            return reponse["resultat"]
        raise ValueError(reponse["erreur"])
    monkeypatch.setitem(outils.OUTILS, "metadonnees", outils.Outil(d.nom, d.description, d.arguments, rendre))
    claude.jouer({"structured_output": {"sortie": None, "outils": [{"nom": "metadonnees", "arguments": "{\"source\": \"S001\"}"}]}}, {"proposer": None})
    r = lancer(c, **M09)
    c.post(f"/runs/{r['code']}/accord", {"empreinte": apercu(c, r)["empreinte"]})
    vider()
    t, parti = detail(c, r["code"]), json.dumps(claude.appels(), ensure_ascii=False)
    assert "Etcheverry" not in parti and "Etcheverry" not in json.dumps(t, ensure_ascii=False)
    assert (len(claude.appels()), t["etat"]) == ((2, "a_revoir") if partie else (1, "attente_entree")), t["motif"]
    if partie:
        assert "La pièce de [masqué] est absente." in parti
    else:
        assert "réponse d'outil" in t["motif"]


def test_toute_la_requete_est_regardee(client, claude):  # noqa: F811
    c = client
    c.importer("a.txt", "La barque part à 21 h 07.\n", droit="autorise", transmissible=True, producteur="Cabinet Delcroze", cote="D 12")
    reel(c)
    r = lancer(c, **{**M09, "modules": ["M09", "M10"], "question": "Que faisait Yannig Trevalec ?", "question_lecture": "Où était Huguette Sabourdy ?"})
    ts = {x["terme"]: {p["ref"] for p in x["passages"]} for x in apercu(c, r)["a_traiter"]["termes"]}
    assert ts == {"Delcroze": {"S001"}, "Yannig Trevalec": {"question"}, "Huguette Sabourdy": {"question"}}


@pytest.mark.transversal("Q05")
def test_ce_que_voit_un_autre_membre(dossier, compte):
    c, an, resp = dossier, compte(), compte()
    c.importer("b.txt", "La lampe était chez Bixente Etcheverry.\n", droit="autorise", transmissible=True)
    c.envoyer("PUT", "/members", {"login": an.login, "role": "analyste"})
    c.envoyer("PUT", "/members", {"login": resp.login, "role": "responsable"})
    an.case = resp.case = c.case
    r = lancer(c, **{**M09, "sources": ["S001", "S002"]})
    a = apercu(an, r)
    assert a["a_traiter"] == {"nombre": 11, "termes": []} and "11 noms" in a["envois"][0]["refus"][0]["motif"]
    for methode, chemin, corps in (("GET", "/termes", None), ("POST", "/termes/declarations", {"termes": ["x"]}), ("POST", "/termes/codes", {"groupes": [{"termes": ["xy"]}]}), ("POST", "/termes/retour", {"termes": ["x"]})):
        an.envoyer(methode, chemin, corps, statut=403)
    # Une pièce restreinte à celui qui a lancé : l'autre responsable ne lit ni ses termes ni son texte.
    with transaction() as db:
        from backend.storage.models import Source, User
        moi = db.scalar(select(User.id).where(User.login == c.login))
        db.execute(update(Source).where(Source.case_id == uuid.UUID(c.case), Source.code == "S002").values(restreinte_a=[str(moi)]))
    a = apercu(resp, r)
    t = json.dumps([a, resp.get("/termes")], ensure_ascii=False)
    assert "Etcheverry" not in t and "lampe" not in t and a["a_traiter"]["nombre"] == 11 and len(a["a_traiter"]["termes"]) == 10
    assert "Etcheverry" in json.dumps(apercu(c, r), ensure_ascii=False)
    tout_coder(c)
    assert apercu(c, r)["envoyable"] and not apercu(resp, r)["envoyable"]   # on n'autorise pas ce qu'on ne peut pas lire


def test_etats_et_retour(dossier):
    c = dossier
    c.post("/termes/declarations", {"termes": ["Mathurin Delcroze"]})
    c.importer("b.txt", "Avec Delcroze. Avec Trevalec. Avec Yannig Trevalec.\n", droit="autorise", transmissible=True)
    t = c.get("/termes")
    assert [x["terme"] for x in t["pas_personnels"]] == ["Mathurin Delcroze"] and "laisse passer des noms" in t["avertissement"]
    p = {x["terme"]: x["code_propose"] for x in t["a_traiter"]}
    assert "Delcroze" in p and "Mathurin Delcroze" not in p and p["Trevalec"] == p["Yannig Trevalec"]   # le terme exact, pas ses parties
    assert c.post("/termes/codes", {"groupes": [{"termes": ["Trevalec", "Yannig Trevalec"]}]}) == {"codes": ["P-01"]}
    assert sorted((x["code"], x["terme"]) for x in c.get("/termes")["codes"]) == [("P-01", "Trevalec"), ("P-01", "Yannig Trevalec")]
    a = c.post("/apercu-contexte", {"sources": ["S002"], "role": "R03"})
    assert a["fragments"][0]["texte"] == "Avec Delcroze. Avec P-01. Avec P-01."
    assert "autre" in c.post("/termes/codes", {"groupes": [{"termes": ["Salif Ouedraogo"], "code": "P-01"}]}, statut=409)["erreur"]["message"]
    c.post("/termes/retour", {"termes": ["Yannig Trevalec", "Mathurin Delcroze"]})
    t = c.get("/termes")
    assert t["codes"] == [{"terme": "Trevalec", "code": "P-01"}] and t["pas_personnels"] == [] and "Mathurin Delcroze" in {x["terme"] for x in t["a_traiter"]}
    c.post("/termes/retour", {"termes": ["Personne d'Inconnu"]}, statut=404)
    c.envoyer("DELETE", "/correspondances/P-01")
    assert c.get("/termes")["codes"] == []


def test_aucune_trace_des_termes(dossier):
    c = dossier
    c.get("/termes")
    c.post("/termes/declarations", {"termes": NOMS[:3]}, cle="k1")
    c.post("/termes/codes", {"groupes": [{"termes": [n]} for n in NOMS[3:]]}, cle="k2")
    c.post("/termes/retour", {"termes": NOMS[2:4]}, cle="k3")
    with transaction() as db:
        cid = uuid.UUID(c.case)
        actions = {a.action: a.objet for a in db.scalars(select(Audit).where(Audit.case_id == cid))}
        traces = json.dumps([actions, [e.donnees for e in db.scalars(select(Evenement).where(Evenement.case_id == cid))],
                             [i.reponse for i in db.scalars(select(Idempotence).where(Idempotence.portee.like(f"{cid}%")))], [t.motif for t in db.scalars(select(Tache).where(Tache.case_id == cid))]],
                            ensure_ascii=False)
    assert {"termes_lus", "termes_declares", "termes_codes", "termes_remis"} <= set(actions) and actions["termes_declares"] == "3 terme(s)"
    assert not any(m in traces for n in NOMS for m in n.split() if len(m) > 3)


def test_citation_exacte_sous_un_code_a_plusieurs_ecritures():
    from backend.agents.masquage import Masques
    m = Masques([("Yannig Trevalec", "P-01"), ("Trevalec", "P-01")], principales={"P-01": "Yannig Trevalec"})
    assert m.unite("S001", 1, "l1", "Hier, TREVALEC  Yannig dort ; Trevalec rêve.") == "Hier, P-01 dort ; P-01 rêve."
    assert m.retablir("P-01 rêve") == "Trevalec rêve" and m.retablir("P-01 dort") == "TREVALEC  Yannig dort" and m.retablir("P-01 mange") == "Yannig Trevalec mange"
    assert m.donnees({"P-01": 1, "Trevalec": 2, "YANNIG TREVALEC": [3]}) == {"P-01": 1, "P-01 (2)": 2, "P-01 (3)": [3]}
