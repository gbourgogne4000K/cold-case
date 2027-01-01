"""X01 : une réponse ne couvre une ligne que si le passage le montre. Cotes voisines, périodes, affaires et pistes suivies."""
import pytest

from tests.modules.outils import objet

A, EX = "24-117", "comparaison de fibres"
J = "2024-05-03T{}:00+02:00"


def _demande(c, objets, texte="L01 — Affaire 24-117. Demande.", **k):
    c.importer("demande.txt", texte)
    return c.op("X01.1", {"question": "Examiner les objets", "affaire": A, "lignes": [{"id": f"l{i}", "objet": o, "citation": "S001@1:L01"} for i, o in enumerate(objets)], **k})["code"]


def _rep(ref, nature, contenu, **k):
    return {"id": k.pop("id", "r"), "citation": ref, "affaire": A, "nature": nature, "contenu": contenu, **k}


def _rapprocher(c, f, *reps, avis=()):
    c.op("X01.2", {"reponses": list(reps)}, f)
    s = c.op("X01.3", {"avis": list(avis)}, f)["sections"]["3"]["sortie"]
    return s, {x["ligne"]: x["etat"] for x in s["lignes"]}


def _piste(c, n=0):
    return c.get("/pistes")["pistes"][n]


def test_le_passage_d_un_objet_ne_repond_pas_pour_un_autre(client):
    c = client
    f = _demande(c, ["D", "E"])
    c.importer("r.txt", "L01 — Affaire 24-117. Objet D : aucune fibre relevée.")
    e = _rep("S002@1:L01", "resultat_negatif", "aucune fibre relevée", id="re", objet="E")
    s, etats = _rapprocher(c, f, _rep("S002@1:L01", "resultat_negatif", "aucune fibre relevée", id="rd", objet="D"), e)
    assert etats == {"l0": "resultat_negatif", "l1": "ambigue"} and s["constat"].startswith("1 sur 2")
    assert s["incertaines"] == [{"ligne": "l1", "reponse": "re", "raisons": ["le passage ne nomme pas objet « E »"]}]
    # Le lecteur humain peut trancher, avec un motif.
    s, etats = _rapprocher(c, f, e, avis=[{"ligne": "l1", "reponse": "re", "accepte": True, "motif": "titre de page : objet E"}])
    assert etats["l1"] == "resultat_negatif"


def test_examen_et_affaire_compares_a_la_piece(client):
    c = client
    c.importer("d.txt", "L01 — Affaire 24-117. Fibres et sang de l'objet D."), c.importer("r.txt", "L01 — Objet D : aucune fibre relevée."), c.importer("s.txt", "L01 — Affaire 24-117. Objet D : aucune fibre relevée.")
    f = c.op("X01.1", {"question": "Examiner D", "affaire": A, "lignes": [{"id": "fibres", "objet": "D", "examen": EX, "citation": "S001@1:L01"}, {"id": "sang", "objet": "D", "examen": "recherche de sang", "citation": "S001@1:L01"}]})["code"]
    s, _ = _rapprocher(c, f, _rep("S003@1:L01", "resultat_negatif", "aucune fibre relevée", objet="D", examen="recherche de sang"))
    assert s["incertaines"][0]["raisons"] == ["le passage parle de « comparaison de fibres », pas de « recherche de sang »"]
    for affaire in (A, None):       # se taire sur l'affaire ne vaut pas mieux que l'affirmer
        s, etats = _rapprocher(c, f, {**_rep("S002@1:L01", "resultat_negatif", "aucune fibre relevée", objet="D", examen=EX), "affaire": affaire})
        assert etats["fibres"] == "ambigue" and "ne cite nulle part l'affaire" in s["incertaines"][0]["raisons"][0]
    assert _rapprocher(c, f, _rep("S003@1:L01", "resultat_negatif", "aucune fibre relevée", objet="D", examen=EX))[1]["fibres"] == "resultat_negatif"


def test_cotes_voisines_jamais_confondues(client):
    c = client
    f = _demande(c, ["1/12"])
    c.importer("r.txt", "L01 — Affaire 24-117. Scellé 11/2 : sang humain.\nL02 — Scellé 1/12 : voir annexe 71.\nL03 — Affaire 241-17. Scellé 1/12 : sang humain.")
    assert _rapprocher(c, f, _rep("S002@1:L01", "resultat", "sang humain", objet="11/2"))[1] == {"l0": "non_retrouvee"}
    s, etats = _rapprocher(c, f, {**_rep("S002@1:L03", "resultat", "sang humain", objet="1/12"), "affaire": "241-17"})
    assert etats == {"l0": "non_retrouvee"} and s["hors_perimetre"][0]["raisons"] == ["la réponse concerne l'affaire 241-17"]
    renvoi = _rep("S002@1:L02", "renvoi", "voir annexe 71", objet="1/12")
    assert "ne désigne pas" in c.op("X01.2", {"reponses": [{**renvoi, "renvoi_vers": "annexe 7"}]}, f, statut=422)["erreur"]["message"]
    s, _ = _rapprocher(c, f, {**renvoi, "renvoi_vers": "annexe n° 71"})
    assert s["lignes"][0]["renvois"] == ["annexe n° 71"]


def test_le_verbe_a_n_est_pas_l_objet_a(client):
    c = client
    f = _demande(c, ["A"])
    c.importer("r.txt", "L01 — Affaire 24-117. Le laboratoire a comparé les fibres : indistinctes.\nL02 — Objets A et B : fibres indistinctes.")
    c.op("X01.2", {"reponses": [_rep("S002@1:L01", "resultat", "indistinctes", objets_couverts=["A"])]}, f, statut=422)
    assert _rapprocher(c, f, _rep("S002@1:L02", "resultat", "fibres indistinctes", objets_couverts=["A", "B"]))[1] == {"l0": "resultat"}


@pytest.mark.parametrize("attendu, ecrit, texte, etat", [
    ("D 24/117", "D24/117", "Cote D 24/117 : rien à signaler.", "resultat"), ("scellé n° 3", "scellé 3", "Scellés nos 2 et 3 : rien à signaler.", "resultat"),
    ("3", "scellé n° 3", "Le scellé n°3 : rien à signaler.", "resultat"), ("D 24/117", "24/117", "Cote D 24/117 : rien à signaler.", "ambigue"), ("scellé 3", "scellé 3", "Scellés 1 à 5 : rien à signaler.", "ambigue"),
])
def test_cotes_francaises_reconnues_ou_soumises_jamais_refusees(client, attendu, ecrit, texte, etat):
    f = _demande(client, [attendu])
    client.importer("r.txt", f"L01 — Affaire 24-117. {texte}")
    assert _rapprocher(client, f, _rep("S002@1:L01", "resultat", "rien à signaler", objet=ecrit))[1] == {"l0": etat}


def test_periode_absente_ou_d_un_autre_jour(client):
    c = client
    c.importer("d.txt", "L01 — Affaire 24-117. Images du quai de 18 h à 22 h."), c.importer("r.txt", "L01 — Affaire 24-117. Images du quai remises.")
    f = c.op("X01.1", {"question": "Images du quai", "affaire": A, "lignes": [{"id": "q", "lieu": "quai", "debut": J.format("18:00"), "fin": J.format("22:00"), "citation": "S001@1:L01"}]})["code"]
    b = _rep("S002@1:L01", "resultat", "remises", lieu="quai")
    s, etats = _rapprocher(c, f, b)
    assert etats == {"q": "ambigue"} and s["incertaines"][0]["raisons"] == ["période non précisée par la réponse"]
    lendemain = {"debut": "2024-05-04T18:00:00+02:00", "fin": "2024-05-04T22:00:00+02:00"}
    assert _rapprocher(c, f, {**b, **lendemain})[1] == {"q": "non_retrouvee"}
    c.op("X01.3", {"avis": [{"ligne": "q", "reponse": "r", "accepte": True, "motif": "même caméra"}]}, f, statut=422)
    c.op("X01.4", {}, f)
    assert c.get("/pistes")["total"] == 1
    # Un résultat négatif sur une partie de la période ne couvre pas le reste.
    s, etats = _rapprocher(c, f, {**b, "nature": "resultat_negatif", "debut": J.format("18:00"), "fin": J.format("20:00")})
    assert etats == {"q": "partielle"} and s["lignes"][0]["periodes"]["manquant"] == [[J.format("20:00"), J.format("22:00")]]
    assert _rapprocher(c, f, {**b, "debut": J.format("17:00"), "fin": J.format("23:00")})[1] == {"q": "resultat"}


def _renvoi(c, f, avec=(), **k4):
    _rapprocher(c, f, _rep("S002@1:L01", "renvoi", "voir annexe 7", objet="E", renvoi_vers="annexe 7"), *avec)
    return c.op("X01.4", k4, f)["sections"]["4"]["sortie"]


def test_la_piste_suit_sa_ligne_jusqu_a_la_reponse(client):
    c = client
    f = _demande(c, ["E"], depositaire="labo")
    c.op("X01.2", {"recherche_faite": True}, f), c.op("X01.3", {}, f), c.op("X01.4", {}, f)
    assert _piste(c)["action"]["document"].startswith("réponse à la demande")
    c.importer("r.txt", "L01 — Affaire 24-117. Objet E : voir annexe 7.")
    _renvoi(c, f)
    p = _piste(c)
    assert c.get("/pistes")["total"] == 1 and p["action"]["document"] == "annexe 7" and {x["ref"] for x in p["premisses"]} == {"S001@1:L01", "S002@1:L01"}
    c.importer("a.txt", "L01 — Affaire 24-117, annexe 7. Objet E : sang.")
    _renvoi(c, f, [_rep("S003@1:L01", "resultat", "sang", id="r7", objet="E")])
    assert [(p["etat"], p["comblee_par"]) for p in c.get("/pistes")["pistes"]] == [("a_revoir", ["S003@1:L01"])]
    assert c.get(f"/objects/{p['code']}/revisions")[0]["donnees"]["action"]["document"].startswith("réponse à la demande")


def test_deux_pistes_d_une_meme_ligne_sont_toutes_comblees(client):
    """La première, partagée avec une autre fiche, ne peut pas être réécrite : les deux doivent passer à revoir."""
    c = client
    f = _demande(c, ["E"])
    g = c.op("X01.1", {"question": "Examiner les objets", "affaire": A, "lignes": [{"id": "x", "objet": "E", "citation": "S001@1:L01"}]})["code"]
    for k in (f, g):
        c.op("X01.2", {"recherche_faite": True}, k), c.op("X01.3", {}, k), c.op("X01.4", {}, k)
    assert c.get("/pistes")["total"] == 1
    c.importer("r.txt", "L01 — Affaire 24-117. Objet E : voir annexe 7."), _renvoi(c, f)
    assert c.get("/pistes")["total"] == 2
    c.importer("a.txt", "L01 — Affaire 24-117, annexe 7. Objet E : sang.")
    _renvoi(c, f, [_rep("S003@1:L01", "resultat", "sang", id="r7", objet="E")])
    assert {p["etat"] for p in c.get("/pistes")["pistes"]} == {"a_revoir"}


def test_deux_affaires_deux_pistes(client):
    c = client
    c.importer("d.txt", "L01 — Affaire 24-117. Examiner l'objet E.\nL02 — Affaire 19-002. Examiner l'objet E."), c.importer("r.txt", "L01 — Affaire 24-117. Objet E : voir annexe 7.\nL02 — Affaire 19-002. Objet E : voir annexe 7.")
    for n, a in enumerate((A, "19-002"), 1):
        f = c.op("X01.1", {"question": "Examiner E", "affaire": a, "lignes": [{"id": "e", "objet": "E", "citation": f"S001@1:L0{n}"}]})["code"]
        c.op("X01.2", {"reponses": [{**_rep(f"S002@1:L0{n}", "renvoi", "voir annexe 7", objet="E", renvoi_vers="annexe 7"), "affaire": a}]}, f), c.op("X01.3", {}, f), c.op("X01.4", {}, f)
    assert [sorted(x["ref"] for x in p["premisses"]) for p in c.get("/pistes")["pistes"]] == [["S001@1:L01", "S002@1:L01"], ["S001@1:L02", "S002@1:L02"]]


def test_piste_rejetee_ne_revient_pas_sous_un_autre_depositaire(client):
    c = client
    f = _demande(c, ["E"], depositaire="labo")
    c.importer("r.txt", "L01 — Affaire 24-117. Objet E : voir annexe 7.")
    _renvoi(c, f)
    c.post("/pistes/PISTE01/decision", {"decision": "rejeter", "motif": "sans intérêt", "reouverture": "arrivée de l'annexe 7"})
    g = c.op("X01.1", {"question": "Examiner les objets", "affaire": A, "depositaire": "laboratoire", "lignes": [{"id": "l0", "objet": "E", "citation": "S001@1:L01"}]})["code"]
    _renvoi(c, g)
    ps = c.get("/pistes")
    assert [(p["code"], p["etat"]) for p in ps["pistes"]] == [("PISTE01", "rejetee")] and ps["prioritaires"] == [] and [o["fiche"] for o in ps["pistes"][0]["origines"]] == [f, g]


def test_urgence_apprise_ensuite_enregistree_sans_rouvrir(client):
    c = client
    f = _demande(c, ["E"])
    c.importer("r.txt", "L01 — Affaire 24-117. Objet E : voir annexe 7.")
    _renvoi(c, f)
    c.post("/pistes/PISTE01/decision", {"decision": "mettre_en_attente", "motif": "attendre le greffe", "reouverture": "réponse du greffe"})
    _renvoi(c, f, urgence_conservation="destruction le 3 mars", cout="120 euros", delai="2 jours")
    p = _piste(c)
    assert c.get("/pistes")["urgences_de_conservation"] == [{"code": "PISTE01", "urgence": "destruction le 3 mars"}]
    assert (p["etat"], p["action"]["cout"], p["action"]["delai"], p["decision"]["motif"]) == ("en_attente", "120 euros", "2 jours", "attendre le greffe")
    _renvoi(c, f, urgence_conservation="destruction le 3 mars", cout="120 euros", delai="2 jours")
    assert _piste(c)["rev"] == p["rev"]


def _nouveaute(c, dec, ref="S002@1:L01"):
    f = c.op("X01.1", {"question": "Examiner E", "affaire": A, "decision": dec, "lignes": [{"id": "e", "objet": "E", "citation": "S001@1:L01"}]})["code"]
    _rapprocher(c, f, _rep(ref, "renvoi", "voir annexe 7", objet="E", renvoi_vers="annexe 7"))
    return c.get(f"/pistes/{c.op('X01.4', {}, f)['sections']['4']['sortie']['pistes'][0]['piste']}")["nouveaute"]["etat"]


@pytest.fixture
def n(client):
    client.importer("d.txt", "L01 — Affaire 24-117. Examiner l'objet E."), client.importer("r.txt", "L01 — Affaire 24-117. Objet E : voir annexe 7.")
    return client


def test_la_decision_qui_cite_les_passages_les_a_traites(n):
    assert _nouveaute(n, objet(n, "CONCL", {"texte": "renvoi vu, sans suite"}, deps=["S001@1:L01", "S002@1:L01"])) == "deja_traite"
    assert n.get("/pistes")["prioritaires"] == []


def test_conclusion_appuyee_sur_une_assertion(n):
    from tests.modules.outils import assertion
    a = assertion(n, "S002@1:L01", "L'objet E renvoie à l'annexe 7")
    objet(n, "CONCL", {"texte": "renvoi vu"}, deps=[a])
    assert _nouveaute(n, None) == "partiellement_traite"


@pytest.mark.parametrize("cite, texte, attendu", [(True, "Objet E : voir annexe 7.", "deja_traite"), (False, "Objet E : voir annexe 7.", "traitement_anterieur_inconnu"), (False, "Objet E, fibres rouges : voir annexe 7.", "nouveau_depuis_la_decision")])
def test_nouvelle_version_de_la_meme_piece(n, cite, texte, attendu):
    """Recopier un passage dans une nouvelle version n'en fait pas un élément nouveau ; un texte ajouté, si."""
    dec = objet(n, "CONCL", {"texte": "close"}, deps=["S001@1:L01", "S002@1:L01"] if cite else [])
    n.importer("r2.txt", f"L01 — Affaire 24-117. {texte} ", precedente="S002", nature_version="reproduction")
    assert _nouveaute(n, dec, "S003@1:L01") == attendu


def test_extension_coupee_hors_des_priorites(n):
    dec = objet(n, "CONCL", {"texte": "close"})
    _nouveaute(n, dec)
    assert [p["code"] for p in n.get("/pistes")["prioritaires"]] == ["PISTE01"]
    n.envoyer("PUT", "/extensions", {"inactives": ["X01"]})
    ps = n.get("/pistes")
    assert ps["prioritaires"] == [] and ps["pistes"][0]["extension_desactivee"]        # toujours dans la liste, pour l'audit
    n.envoyer("PUT", "/extensions", {"inactives": []})
    assert [p["code"] for p in n.get("/pistes")["prioritaires"]] == ["PISTE01"]
