import pytest

from tests.modules.outils import objet

A = "24-117"
DEM = "L01 — Affaire 24-117. Comparer les fibres des objets A, B, C, D et E."
REP = """L01 — Affaire 24-117, rapport terminé.
L02 — Objet A : fibres indistinctes du témoin.
L03 — Objet B : fibres indistinctes du témoin.
L04 — Objet C : fibres indistinctes du témoin.
L05 — Objet D : aucune fibre relevée.
L06 — Objet E : voir annexe 7."""
EX = "comparaison de fibres"


def _rep(i, obj, ref, nature, contenu, **k):
    return {"id": i, "citation": ref, "affaire": A, "nature": nature, "contenu": contenu, "objet": obj, "examen": EX, **k}


REPS = [_rep("ra", "A", "S002@1:L02", "resultat", "fibres indistinctes du témoin"), _rep("rb", "B", "S002@1:L03", "resultat", "fibres indistinctes du témoin"), _rep("rc", "C", "S002@1:L04", "resultat", "fibres indistinctes du témoin"),
        _rep("rd", "D", "S002@1:L05", "resultat_negatif", "aucune fibre relevée"), _rep("re", "E", "S002@1:L06", "renvoi", "voir annexe 7", renvoi_vers="annexe 7")]


@pytest.fixture
def x(client):
    c = client
    c.importer("demande.txt", DEM), c.importer("rapport.txt", REP)
    c.dec = objet(c, "CONCL", {"texte": "Examens terminés, piste close"}, titre="Décision initiale")
    c.f = c.op("X01.1", {"question": "Comparer les fibres des cinq objets", "affaire": A, "decision": c.dec, "depositaire": "laboratoire",
                         "lignes": [{"id": o.lower(), "objet": o, "examen": EX, "citation": "S001@1:L01"} for o in "ABCDE"]})["code"]
    return c


def _jusqu_au_bout(c, reps, avis=()):
    c.op("X01.2", {"reponses": reps, "cloture": "S002@1:L01"}, c.f)
    c.op("X01.3", {"avis": list(avis)}, c.f)
    return c.op("X01.4", {}, c.f)


def _s(c, k):
    return c.get(f"/fiches/{c.f}")["sections"][str(k)]["sortie"]


@pytest.mark.recette("X01")
@pytest.mark.couvre("X01.1", "X01.2", "X01.3", "X01.4")
def test_cinquieme_objet_puis_annexe(x):
    c = x
    _jusqu_au_bout(c, REPS)
    s = _s(c, 3)
    assert (s["resultats_explicites"], s["attendues"]) == (4, 5) and {r["ligne"]: r["etat"] for r in s["lignes"]} == {"a": "resultat", "b": "resultat", "c": "resultat", "d": "resultat_negatif", "e": "renvoi"}
    assert s["cloture_administrative"] and len(_s(c, 1)["lignes"]) == 5 and _s(c, 2)["reponses"][4]["renvoi_vers"] == "annexe 7"
    p = c.get("/pistes")
    assert p["total"] == 1 and p["prioritaires"][0]["action"]["document"] == "annexe 7" and p["prioritaires"][0]["decision_anterieure"] == c.dec
    k = p["pistes"][0]
    assert "ne dit pas que l'opération n'a pas été faite" in k["inconnu"][0] and {y["ref"] for y in k["premisses"]} == {"S001@1:L01", "S002@1:L06"}
    # Rejouer le même relevé, ou réimporter la même pièce, ne crée pas de deuxième alerte.
    c.importer("encore.txt", REP)
    _jusqu_au_bout(c, REPS)
    c.post(f"/fiches/{c.f}/recalcul", {"motif": "rejeu"})
    assert c.get("/pistes")["total"] == 1 and c.get(f"/pistes/{k['code']}")["rev"] == k["rev"]
    # Un objet E d'une autre affaire : aucun rapprochement.
    c.importer("autre.txt", "L01 — Affaire 19-002. Objet E : fibres différentes du témoin.")
    autre = {**_rep("rx", "E", "S003@1:L01", "resultat", "fibres différentes du témoin"), "affaire": "19-002"}
    _jusqu_au_bout(c, [*REPS, autre])
    s = _s(c, 3)
    assert s["resultats_explicites"] == 4 and s["hors_perimetre"][0]["reponse"] == "rx" and c.get(f"/pistes/{k['code']}")["etat"] == "a_verifier"
    c.op("X01.3", {"avis": [{"ligne": "e", "reponse": "rx", "accepte": True, "motif": "même lettre"}]}, c.f, statut=422)
    # L'annexe arrive : résultat rattaché, piste à revoir, ancienne lacune toujours lisible, décision passée intacte.
    c.importer("annexe7.txt", "L01 — Affaire 24-117, annexe 7. Objet E : fibres différentes du témoin.")
    _jusqu_au_bout(c, [*REPS, autre, _rep("r7", "E", "S004@1:L01", "resultat", "fibres différentes du témoin")])
    assert _s(c, 3)["resultats_explicites"] == 5 and _s(c, 4)["pistes"][0]["situation"] == "comblée, à revoir"
    q = c.get(f"/pistes/{k['code']}")
    assert q["etat"] == "a_revoir" and q["comblee_par"] == ["S004@1:L01"]
    h = c.get(f"/objects/{k['code']}/revisions")
    assert h[0]["etat"] == "a_verifier" and "non retrouvé" in h[0]["donnees"]["inconnu"][0]
    assert c.get(f"/objects/{c.dec}")["rev"] == 1
    assert any(d["objet"] == k["code"] and d["apres"] == "a_revoir" for d in c.get("/revisions")["decisions"])


def test_periode_partiellement_couverte(client):
    c = client
    c.importer("d.txt", "L01 — Affaire 24-117. Images du quai de 18 h à 22 h."), c.importer("r.txt", "L01 — Affaire 24-117. Images du quai remises en deux fichiers.")
    j = "2024-05-03T{}:00+02:00"
    c.f = c.op("X01.1", {"question": "Images du quai", "affaire": A, "lignes": [{"id": "q", "lieu": "quai", "debut": j.format("18:00"), "fin": j.format("22:00"), "citation": "S001@1:L01"}]})["code"]
    c.op("X01.2", {"reponses": [{"id": "r1", "citation": "S002@1:L01", "affaire": A, "lieu": "quai", "nature": "resultat", "contenu": "deux fichiers", "plages_fournies": [[j.format("18:00"), j.format("20:00")], [j.format("20:30"), j.format("22:00")]]}]}, c.f)
    r = c.op("X01.3", {}, c.f)["sections"]["3"]["sortie"]["lignes"][0]
    assert r["etat"] == "partielle" and r["periodes"]["manquant_s"] == 1800 and r["periodes"]["manquant"] == [[j.format("20:00"), j.format("20:30")]]
    c.op("X01.4", {}, c.f)
    assert "ne dit pas qu'il ne s'est rien passé" in c.get("/pistes")["pistes"][0]["inconnu"][0]
    assert any(v["type"] == "bandes" for v in c.get(f"/fiches/{c.f}")["vues"])


@pytest.mark.limite("X01.1", "X01.2", "X01.3", "X01.4")
def test_refus_et_ambiguite(x):
    c = x
    li = {"id": "a", "objet": "A et B", "citation": "S001@1:L01"}
    c.op("X01.1", {"question": "Comparer", "affaire": A, "lignes": [li]}, statut=422)
    c.op("X01.3", {}, c.f, statut=409), c.op("X01.4", {}, c.f, statut=409), c.op("X01.2", {}, c.f, statut=409)
    c.op("X01.2", {"reponses": [{**REPS[0], "citation": "S001@1:L01", "contenu": "Comparer les fibres"}]}, c.f, statut=422)
    c.op("X01.2", {"reponses": [{**REPS[0], "objets_couverts": ["A", "E"]}]}, c.f, statut=422)
    # Une réponse qui ne nomme pas l'objet reste incertaine, jamais rattachée d'office.
    c.op("X01.2", {"reponses": [{"id": "r", "citation": "S002@1:L01", "affaire": A, "examen": EX, "nature": "resultat", "contenu": "rapport terminé"}]}, c.f)
    r = c.op("X01.3", {}, c.f)
    assert r["etat_operation"] == "partielle" and {y["etat"] for y in r["sections"]["3"]["sortie"]["lignes"]} == {"ambigue"}
    r = c.op("X01.3", {"avis": [{"ligne": o, "reponse": "r", "accepte": False, "motif": "objet non nommé"} for o in "abcde"]}, c.f)
    assert {y["etat"] for y in r["sections"]["3"]["sortie"]["lignes"]} == {"non_retrouvee"}


def test_demande_entierement_couverte_ne_cree_rien(client):
    """Cas sans anomalie."""
    c = client
    c.importer("d.txt", "L01 — Affaire 24-117. Examiner l'objet A."), c.importer("r.txt", "L01 — Affaire 24-117. Objet A : rien à signaler.")
    c.f = c.op("X01.1", {"question": "Examiner A", "affaire": A, "lignes": [{"id": "a", "objet": "A", "citation": "S001@1:L01"}]})["code"]
    c.op("X01.2", {"reponses": [{"id": "r", "citation": "S002@1:L01", "affaire": A, "objet": "A", "nature": "resultat_negatif", "contenu": "rien à signaler"}]}, c.f)
    c.op("X01.3", {}, c.f)
    assert c.op("X01.4", {}, c.f)["sections"]["4"]["sortie"]["sans_lacune"] and c.get("/pistes") | {"pistes": []} == c.get("/pistes") and c.get("/pistes")["prioritaires"] == []


def test_decision_rejet_reouverture_et_desactivation(x, compte):
    c = x
    _jusqu_au_bout(c, REPS)
    code = c.get("/pistes")["pistes"][0]["code"]
    u = f"/pistes/{code}/decision"
    c.post(u, {"decision": "rejeter", "motif": "annexe sans intérêt"}, statut=422)
    c.post(u, {"decision": "rejeter", "motif": "annexe sans intérêt", "reouverture": "arrivée de l'annexe 7"})
    _jusqu_au_bout(c, REPS)
    assert c.get(f"/pistes/{code}")["etat"] == "rejetee" and c.get("/pistes")["prioritaires"] == []      # ne réapparaît pas
    b = compte()
    c.envoyer("PUT", "/members", {"login": b.login, "role": "analyste"})
    b.case = c.case
    b.post(u, {"decision": "rouvrir", "motif": "nouvel avis"}, statut=403)
    c.post(u, {"decision": "rouvrir", "motif": "nouvel avis reçu"})
    d = c.get(f"/pistes/{code}")
    assert d["etat"] == "a_verifier" and d["decision"]["precedente"]["decision"] == "rejeter"
    assert c.get("/pistes", params={"etat": "rejetee"})["pistes"] == [] and c.get("/pistes", params={"source": "S002", "acte": "fibres"})["pistes"][0]["code"] == code
    c.envoyer("PUT", "/extensions", {"inactives": ["X01"]})
    assert c.op("X01.4", {}, c.f, statut=403)["erreur"]["code"] == "interdit" and len(c.get("/operations")) == 260
