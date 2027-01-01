"""X02 à X05 : questions toutes gardées, indépendance vérifiée, cotes et tests recommandés pour la bonne raison."""
from fractions import Fraction

import pytest

from tests.extensions.test_x03_x05 import REG, SC, _iss, _tests, f, s  # noqa: F401 - montages partagés
from tests.extensions.test_x04 import BAS, ECRAN, PTS, A, B, c  # noqa: F401
from tests.modules.outils import assertion, hypothese, objet


def _m(i, ref, reprend=(), **k):
    return {"id": i, "citation": ref, "reprend": list(reprend), "mode": "direct", **k}


@pytest.fixture
def ch(client):
    for n, t in (("a", "Le badge B a ouvert la porte. Le véhicule gris est passé."), ("b", "Le titulaire était dans le hall. Le véhicule gris est passé."),
                 ("c", "Le titulaire était dans le hall. Le conducteur du véhicule est identifié."), ("d", "Photographie : le titulaire est dans le hall.")):
        client.importer(f"{n}.txt", f"L01 — {t}")
    client.f = client.op("X02.1", {"decisive": "m3", "maillons": [_m("m1", "S001@1:L01"), _m("m2", "S002@1:L01", ["m1"]), _m("m3", "S003@1:L01", ["m2"])]})["code"]
    client.op("X02.2", {}, client.f)
    return client


def _appui(ref, maillon="m2", **k):
    return {"champ": "sujet", "maillon": maillon, "citation": ref, "documente": "titulaire dans le hall", "ne_documente_pas": "qui a utilisé le badge", "repond": True, **k}


def _appuyer(c, *appuis, **kw):
    return c.op("X02.3", {"appuis": list(appuis), "recherche": ["registre"]}, c.f, **kw)


def test_deux_precisions_du_meme_champ(ch):
    r = _appuyer(ch)["sections"]["3"]["sortie"]["sans_support"]
    assert [(x["introduit_par"], x["question"]) for x in r] == [("m2", "Qui a utilisé l'objet ou le compte ?"), ("m3", "Qui conduisait le véhicule ?")]
    ch.op("X02.4", {}, ch.f)
    assert {p["question"] for p in ch.get("/pistes")["pistes"]} == {x["question"] for x in r}
    assert "indiquez le maillon" in _appuyer(ch, _appui("S004@1:L01", None), statut=422)["erreur"]["message"]
    g = objet(ch, "G", {"description": "photo", "origine": "S004@1:L01", "membres": ["S004@1:L01"], "justification": "tirage"})
    # L'appui ferme sa question, pas l'autre ; et seule sa piste passe à revoir.
    assert [x["introduit_par"] for x in _appuyer(ch, _appui("S004@1:L01", famille=g))["sections"]["3"]["sortie"]["sans_support"]] == ["m3"]
    ch.op("X02.4", {}, ch.f)
    assert {p["question"]: (p["etat"], p["comblee_par"]) for p in ch.get("/pistes")["pistes"]} == {"Qui a utilisé l'objet ou le compte ?": ("a_revoir", ["S004@1:L01"]), "Qui conduisait le véhicule ?": ("a_verifier", [])}


def test_independance_verifiee(ch):
    etrangere = objet(ch, "G", {"description": "autre", "origine": "S001@1:L01", "membres": [], "justification": "x"})
    assert "même origine" in _appuyer(ch, _appui("S004@1:L01", famille=etrangere), statut=422)["erreur"]["message"]
    ch.importer("e.txt", "L01 — Autre texte sans rapport."), ch.importer("f.txt", "L01 — Copie : le titulaire était dans le hall.", precedente="S002"), ch.importer("g.txt", "L01 — Le titulaire est dans le hall, annexe.", parent="S002")
    vide = objet(ch, "G", {"description": "autre", "origine": "S005@1:L01", "membres": ["S005@1:L01"], "justification": "x"})
    r = _appuyer(ch, _appui("S004@1:L01", famille=vide))["sections"]["3"]
    assert r["sortie"]["appuis"][0]["independance"] == f"indépendance non établie : {vide} ne contient pas ce passage" and len(r["sortie"]["sans_support"]) == 2 and r["alertes"]
    assert "autre version de S002" in _appuyer(ch, _appui("S006@1:L01", famille=vide), statut=422)["erreur"]["message"]
    tiree = objet(ch, "G", {"description": "annexe", "origine": "S007@1:L01", "membres": ["S007@1:L01"], "justification": "x"})
    r = _appuyer(ch, _appui("S007@1:L01", famille=tiree))["sections"]["3"]["sortie"]
    assert "même ensemble que S002" in r["appuis"][0]["independance"] and len(r["sans_support"]) == 2
    # Une famille qui ne nomme le passage que par son assertion le contient bien.
    a = assertion(ch, "S004@1:L01", "Le titulaire est dans le hall")
    par_a = objet(ch, "G", {"description": "photo", "origine": "S005@1:L01", "membres": [a], "justification": "x"})
    assert _appuyer(ch, _appui("S004@1:L01", famille=par_a))["sections"]["3"]["sortie"]["appuis"][0]["independance"] == "origine distincte"


def test_deux_chaines_dans_la_meme_note(client):
    client.importer("a.txt", "L01 — Le badge B a ouvert la porte nord.\nL02 — Le badge C a ouvert la porte sud."), client.importer("n.txt", "L01 — Le titulaire P était dans le hall.\nL02 — Le titulaire Q était dans la cave.")
    for i in (1, 2):
        k = client.op("X02.1", {"decisive": "m2", "maillons": [_m("m1", f"S001@1:L0{i}"), _m("m2", f"S002@1:L0{i}", ["m1"])]})["code"]
        client.op("X02.2", {}, k), client.op("X02.3", {"recherche": ["registre"]}, k), client.op("X02.4", {}, k)
    assert [sorted(x["ref"] for x in p["premisses"]) for p in client.get("/pistes")["pistes"]] == [["S001@1:L01", "S002@1:L01"], ["S001@1:L02", "S002@1:L02"]]


def test_heure_a_la_demi_seconde(ch):
    j = "2024-05-03T20:12:{}+02:00"
    d = {"decisive": "m2", "maillons": [_m("m1", "S001@1:L01", debut=j.format("00")), _m("m2", "S002@1:L01", ["m1"], debut=j.format("00.500"))]}
    assert ch.op("X02.1", d)["sections"]["1"]["sortie"]["maillons"][1]["min_s"] == "1/2"
    d["maillons"][1] |= {"debut": j.format("00.700"), "fin": j.format("00.200")}
    assert "inversé" in ch.op("X02.1", d, statut=422)["erreur"]["message"]


# --- X03 -------------------------------------------------------------------------------------------

def _fr(i, ref, lecture, **k):
    return {"id": i, "citation": ref, "lecture": lecture, "genre": "lot", **k}


def test_origine_commune_possible(client):
    client.importer("photo.txt", "L01 — inscription AX-7?4\nL02 — recadrage AX-?34"), client.importer("copie.txt", "L01 — reproduction AX-?34", precedente="S001"), client.importer("autre.txt", "L01 — étiquette AX-?34")
    def s1(b, **k):
        r = client.op("X03.1", {"fragments": [_fr("a", "S001@1:L01", "AX-7?4", **k.pop("a", {})), _fr("b", b, "AX-?34", **k)]})
        return r["code"], r["sections"]["1"]["sortie"]["origine_commune_possible"], r["alertes"]
    assert s1("S001@1:L02")[1] == s1("S002@1:L01")[1] == s1("S001@1:L02", a={"cliche": "cliché 12"})[1] == [["a", "b"]]
    assert "même pièce" in s1("S001@1:L02")[2][0]
    assert s1("S003@1:L01")[1:] == ([], []) and s1("S001@1:L02", a={"cliche": "cliché 12"}, cliche="cliché 13")[1] == []
    k = s1("S001@1:L02")[0]
    client.importer("reg.txt", "L01 — AX-714\nL02 — AX-734")
    client.op("X03.2", {"nom": "registre", "complet": "non", "candidats": [{"code": x, "citation": f"S004@1:L0{i}"} for i, x in enumerate(("AX-714", "AX-734"), 1)]}, k)
    client.op("X03.3", {"meme_identifiant": True}, k), client.op("X03.4", {"controle": "relire l'original", "document": "photographie"}, k)
    assert "origine commune" in client.get("/pistes")["pistes"][0]["decharge"]


@pytest.mark.parametrize("nom", ["Jean Dupont", "Jean DUPONT", "DUPONT Jean", "DUPONT", "Dupont", "jean dupont", "Dup?nt", "D'Artagnan"])
def test_aucune_recherche_de_nom(f, nom):  # noqa: F811
    msg = "nom de personne"
    assert msg in f.op("X03.1", {"fragments": [_fr("a", "S001@1:L01", nom)]}, statut=422)["erreur"]["message"]
    assert msg in f.op("X03.1", {"fragments": [_fr("a", "S001@1:L01", "AX-7?4", variantes=[nom])]}, statut=422)["erreur"]["message"]
    k = f.op("X03.1", {"fragments": [_fr("a", "S001@1:L01", "AX-7?4")]})["code"]
    assert msg in f.op("X03.2", {"nom": "registre", "complet": "non", "candidats": [{"code": nom, "citation": "S003@1:L01"}]}, k, statut=422)["erreur"]["message"]


def test_champs_de_personne_refuses_references_gardees(f):  # noqa: F811
    for ch in ({"titulaire": "x"}, {"Nom du client": "x"}, {"mention": "Jean DUPONT"}):
        f.op("X03.1", {"fragments": [_fr("a", "S001@1:L01", "AX-7?4", contraintes=ch)]}, statut=422)
    k = f.op("X03.1", {"fragments": [_fr("a", "S001@1:L01", "AX-7?4", contraintes={"couleur": "rouge vif"})]})["code"]
    f.op("X03.2", {"nom": "registre", "complet": "non", "candidats": [{"code": "AX-714", "citation": "S003@1:L01", "champs": {"propriétaire": "x"}}]}, k, statut=422)
    for lecture in ("ABC-??", "ZZ-?", "lot ??-B", "12 mars ????", "?? mars ????", "D 24/1?7", "scellé n° ?"):
        f.op("X03.1", {"fragments": [_fr("a", "S001@1:L01", lecture)]})


def test_corriger_un_fragment_ne_perime_pas_le_registre(f):  # noqa: F811
    k = f.op("X03.1", {"fragments": [_fr("a", "S001@1:L01", "AX-7?4")]})["code"]
    f.op("X03.2", {"nom": "registre", "complet": "non", "candidats": [{"code": x, "citation": f"S003@1:L0{i}"} for i, x in enumerate(REG, 1)]}, k)
    f.op("X03.1", {"fragments": [_fr("a", "S002@1:L01", "AX-?34")]}, k)
    assert f.op("X03.3", {"meme_identifiant": True}, k)["sections"]["3"]["sortie"]["retenus"] == ["AX-734", "AX-834"]


# --- X04 -------------------------------------------------------------------------------------------

def _sensibles(c, variantes, obstacles):
    k = c.op("X04.1", {"zone": "hall", "positions": PTS, "obstacles": obstacles, "variantes": variantes})["code"]
    c.op("X04.2", {"regards": [{"id": "vue", "details": [A, B]}]}, k), c.op("X04.3", {}, k)
    s = c.op("X04.4", {"document_cotes": "plan"}, k)["sections"]["4"]["sortie"]
    return s["cotes_sensibles"], s["piste"]


def test_seules_les_cotes_qui_changent_le_resultat(c):  # noqa: F811
    loin = {**ECRAN, "nom": "loin", "x1": "50", "x2": "50"}
    sans_effet = {"nom": "aaa", "changements": {"loin.haut": "3"}, "raison": "autre relevé"}
    assert _sensibles(c, [sans_effet], [ECRAN, loin]) == ([], None)
    assert _sensibles(c, [sans_effet, *BAS], [ECRAN, loin])[0] == ["ecran.haut"]
    assert _sensibles(c, [{"nom": "les deux", "changements": {"loin.haut": "3", "ecran.haut": "1,40"}, "raison": "autre relevé"}], [ECRAN, loin])[0] == ["ecran.haut"]
    # Deux écrans superposés : il faut abaisser les deux pour voir, aucune cote ne suffit seule.
    deux = [ECRAN, {**ECRAN, "nom": "double", "x1": "3", "x2": "3"}]
    assert _sensibles(c, [{"nom": "les deux", "changements": {"double.haut": "1,40", "ecran.haut": "1,40"}, "raison": "autre relevé"}], deux)[0] == ["double.haut", "ecran.haut"]


def test_obstacle_oblique_mur_ou_boite(c):  # noqa: F811
    o = {**ECRAN, "nom": "biais", "x1": "1", "y1": "1", "x2": "3", "y2": "3"}
    d = {"zone": "hall", "positions": [{"nom": "P", "x": "0", "y": "2,5", "z": "1,60"}]}
    assert "Précisez la forme" in c.op("X04.1", {**d, "obstacles": [o]}, statut=422)["erreur"]["message"]
    for forme, libre in (("mur", ["P"]), ("boite", [])):       # la visée passe dans le coin de la boîte, pas à travers le mur
        k = c.op("X04.1", {**d, "obstacles": [{**o, "forme": forme}]})["code"]
        c.op("X04.2", {"regards": [{"id": "v", "details": [{**A, "x": "2", "y": "2,5"}]}]}, k)
        assert c.op("X04.3", {}, k)["sections"]["3"]["sortie"]["groupes"][0]["toutes_variantes"] == libre


def test_un_regard_couvre_l_arc_entier():
    from backend.analysis.inverse import meme_regard
    autour = [[1000, 0, 0], [-500, 866, 0], [-500, -866, 0]]
    assert all(meme_regard([0, 0, 0], [a, b], "2") for a in autour for b in autour) and not meme_regard([0, 0, 0], autour, "2")
    assert meme_regard([0, 0, 0], [[1, -1, 0], [1, 0, 0], [1, 1, 0], [0, 0, 5]], 1) and not meme_regard([0, 0, 0], [[1, -1, 0], [1, 0, 0], [1, 1, 0]], Fraction(99, 100))


# --- X05 -------------------------------------------------------------------------------------------

def test_un_test_interdit_ne_cache_pas_le_suivant(s):  # noqa: F811
    k = s.op("X05.1", SC)["code"]
    t = _tests(s)
    t["tests"][1]["autorise"] = False
    s.op("X05.2", t, k)
    assert s.op("X05.3", {}, k)["sections"]["3"]["sortie"]["separent_le_plus"] == ["T01"]
    r = s.op("X05.4", {"conditions_comparables": True}, k)
    assert r["sections"]["4"]["sortie"]["recommandes"] == ["T01"] and not any("Aucun" in a for a in r["alertes"])
    t["tests"][0]["autorise"] = False
    s.op("X05.2", t, k), s.op("X05.3", {}, k)
    assert s.op("X05.4", {"conditions_comparables": True}, k)["alertes"] == ["Aucun test autorisé ne départage ces scénarios."]      # T03, seul autorisé, laisse tout ouvert
    t["tests"][2]["autorise"] = False
    s.op("X05.2", t, k), s.op("X05.3", {}, k)
    assert s.op("X05.4", {"conditions_comparables": True}, k)["alertes"] == ["Aucun de ces tests n'est autorisé : aucune recommandation."]


def test_mode_par_paires_dit_ce_qui_separe(s):  # noqa: F811
    k = s.op("X05.1", {**SC, "exhaustifs": False})["code"]
    s.op("X05.2", _tests(s), k), s.op("X05.3", {}, k)
    r = s.op("X05.4", {"conditions_comparables": True}, k)
    assert "aucun classement" in r["alertes"][0] and "T01, T02 distinguent" in r["alertes"][0] and r["sections"]["4"]["sortie"]["aucune_recommandation"]


@pytest.mark.parametrize("relation", ["incluse", "identique"])
def test_relation_lue_dans_les_deux_sens(s, relation):  # noqa: F811
    h = objet(s, "H", {"question": "q", "proposition": "variante", "relations": [{"avec": "H01", "relation": relation}]}, etat="ouverte")
    r = s.op("X05.1", {**SC, "hypotheses": ["H01", "H02", h]})["sections"]["1"]["sortie"]
    if relation == "identique":
        assert r["fusions"] == {h: "H01"} and r["classement_possible"]
    else:
        assert r["chevauchements"] == [[h, "H01", "incluse"]] and not r["classement_possible"]


def test_relation_portee_par_une_copie(s):  # noqa: F811
    hypothese(s, "sans lien")
    objet(s, "H", {"question": "q", "proposition": "Par la halle", "relations": [{"avec": "H01", "relation": "recouvrement"}]}, etat="ouverte")
    r = s.op("X05.1", {**SC, "hypotheses": ["H01", "H02", "H06"]})["sections"]["1"]["sortie"]
    assert r["fusions"] == {"H06": "H02"} and r["chevauchements"] == [["H02", "H01", "recouvrement"]]
