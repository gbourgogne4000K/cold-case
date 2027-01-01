import pytest

from tests.analysis.vues import verifier_vues

TXT = """L01 - Caméra du quai, affichage 21 h 04 min 30 s au passage d'une silhouette.
L02 - Caméra du quai, affichage 21 h 05 min 30 s au retour de la lumière.
L03 - Registre : la caméra du quai retarde de 2 min 45 s à 3 min 15 s.
L04 - La sirène de 21 h est filmée à 20 h 57 min de la caméra.
L05 - Copie livrée : les heures sont déjà ramenées à l'heure légale.
L06 - Sirène d'essai de 22 h filmée à 21 h 57 min.
L07 - Sirène de minuit filmée à 23 h 50 min."""
ORIGINE = {"nom": "Caméra du quai", "date": "2026-06-02", "fuseau": "Europe/Paris", "lectures": [
    {"cle": "a", "affichage": "21 h 04 min 30 s", "libelle": "silhouette", "citation": "S001@1:L01"},
    {"cle": "b", "affichage": "21 h 05 min 30 s", "libelle": "lumière", "citation": "S001@1:L02"}]}
RETARD = {"sens": "retarde", "ecart_min": "2 min 45 s", "ecart_max": "3 min 15 s", "citation": "S001@1:L03"}
CONTROLE = {"affichage": "20 h 57", "reference_min": "21 h", "reference_max": "21 h", "libelle": "sirène", "citation": "S001@1:L04"}


@pytest.fixture
def cam(client):
    client.importer("camera.txt", TXT)
    return client


def evenement(c, debut="21 h 04 min 30 s", **kw):
    r = c.op("M19.1", {"origine": "2026-06-02T00:00:00+02:00", "actions": [
        {"libelle": "Silhouette au repère", "debut_min": debut, "debut_max": debut, "citation": "S001@1:L01", **kw}]})
    return r["crees"][0]


@pytest.mark.recette("M18")
@pytest.mark.couvre("M18.1", "M18.2", "M18.5")
def test_recette_retard_et_ecart_conserve(cam):
    r = cam.op("M18.1", ORIGINE)
    f, hor = r["code"], r["crees"][0]
    assert r["sections"]["1"]["sortie"]["origine"] == "2026-06-02T00:00:00+02:00"
    r = cam.op("M18.2", {**RETARD, "controle": CONTROLE}, f)
    assert r["etat_operation"] == "realisee"
    s = r["sections"]["2"]["sortie"]
    assert s["correction"] == {"min": 165, "max": 195}
    assert (s["table"][0]["heure_min"], s["table"][0]["heure_max"]) == ("21 h 07 min 15 s", "21 h 07 min 45 s")
    e = evenement(cam, horloge=hor)
    cam.op("M18.5", {"paires": [{"premiere": "a", "seconde": "b"}], "evenements": [{"evenement": e}]}, f)
    lu = cam.get(f"/fiches/{f}")
    verifier_vues(lu["vues"], "tableau", "frise")
    r = cam.post(f"/fiches/{f}/recalcul", {"motif": "rejeu à l'identique"})
    assert (r["changees"], r["erreurs"]) == ([], {})
    lu = lu["sections"]["5"]["sortie"]
    d = lu["differences"][0]
    assert (d["min"], d["max"], d["decalage_partage"]) == (60, 60, True)
    assert d["si_independantes"] == {"min": 30, "max": 90}
    o = cam.get(f"/objects/{e}")
    assert (o["donnees"]["min_s"], o["donnees"]["max_s"], o["donnees"]["horloge"]) == ("76035", "76065", hor)
    assert cam.get(f"/objects/{e}/revisions")[0]["donnees"]["min_s"] == "75870"                 # valeur brute conservée
    etats = {x["operation"]: x["etat"] for x in cam.get("/operations")}
    assert [etats[f"M18.{k}"] for k in (1, 2, 5)] == ["realisee"] * 3


@pytest.mark.limite("M18.5")
@pytest.mark.transversal("Q12")
def test_jamais_de_double_correction(cam):
    r = cam.op("M18.1", ORIGINE)
    f, hor = r["code"], r["crees"][0]
    assert cam.op("M18.5", {"paires": [{"premiere": "a", "seconde": "b"}]}, f, statut=409)["erreur"]["code"] == "en_attente"
    cam.op("M18.2", RETARD, f)
    e = evenement(cam)
    for _ in range(2):
        r = cam.op("M18.5", {"evenements": [{"evenement": e}]}, f)
        assert cam.get(f"/objects/{e}")["donnees"]["min_s"] == "76035"
    assert "seconde fois" in r["alertes"][0]
    cam.post(f"/fiches/{f}/recalcul", {"motif": "essai"})
    assert cam.get(f"/objects/{e}")["donnees"]["min_s"] == "76035"
    # Une valeur changée à la main après correction : brute ou corrigée ? Le module attend.
    o = cam.get(f"/objects/{e}")
    cam.post(f"/objects/{e}/revisions", {"donnees": {**o["donnees"], "min_s": "1"}, "rev_base": o["rev"], "motif": "essai"})
    cam.op("M18.5", {"evenements": [{"evenement": e}]}, f, statut=409)
    cam.op("M18.5", {"evenements": [{"evenement": e, "lecture": "a"}]}, f)
    assert cam.get(f"/objects/{e}")["donnees"]["max_s"] == "76065"
    # Export déjà corrigé : refus.
    cam.op("M18.3", {"export_corrige": "oui", "citation": "S001@1:L05"}, f)
    assert "deux fois" in cam.op("M18.5", {"evenements": [{"evenement": e}]}, f, statut=422)["erreur"]["message"]
    assert hor


@pytest.mark.limite("M18.2")
def test_signe_inverse_refuse_et_signe_non_verifie(cam):
    f = cam.op("M18.1", ORIGINE)["code"]
    m = cam.op("M18.2", {**RETARD, "sens": "avance", "controle": CONTROLE}, f, statut=422)
    assert "Signe inversé" in m["erreur"]["message"]
    assert cam.op("M18.2", RETARD, f)["etat_operation"] == "partielle"
    cam.op("M18.2", {"sens": "retarde", "ecart_min": "165", "citation": "S001@1:L03"}, f, statut=409)
    cam.op("M18.2", {"sens": "retarde", "ecart_min": "165", "ecart_max": "195"}, f, statut=422)
    r = cam.op("M18.2", {"observation": {k: CONTROLE[k] for k in ("affichage", "reference_min", "reference_max")}, "citation": "S001@1:L04"}, f)
    assert r["sections"]["2"]["sortie"]["correction"] == {"min": 180, "max": 180}


@pytest.mark.limite("M18.1")
@pytest.mark.transversal("Q12")
def test_heure_ambigue_inexistante_et_minuit(cam):
    def lire(date, *heures, **kw):
        return cam.op("M18.1", {"nom": "Borne", "date": date, "lectures": [
            {"cle": f"x{i}", "affichage": h, "libelle": "relevé", "citation": "S001@1:L01"} for i, h in enumerate(heures)], **kw})
    r = lire("2026-10-25", "2 h 30")
    assert r["etat_operation"] == "partielle"
    vs = r["sections"]["1"]["sortie"]["lectures"][0]["variantes"]
    assert [v["brut_s"] for v in vs] == [9000, 12600]
    r = cam.op("M18.2", RETARD, r["code"])
    assert len(r["sections"]["2"]["sortie"]["table"]) == 2
    assert cam.op("M18.5", {"paires": [{"premiere": "x0", "seconde": "x0"}]}, r["code"], statut=422)
    assert "A revoir" in lire("2026-03-29", "2 h 30")["alertes"][0].replace("À", "A")
    r = lire("2026-06-02", "23 h 58", "0 h 03", ordre_ecrit=True)["sections"]["1"]["sortie"]["lectures"]
    assert r[1]["variantes"][0]["brut_s"] - r[0]["variantes"][0]["brut_s"] == 300
    assert r[1]["minuit_suppose"]
    cam.op("M18.1", {**ORIGINE, "fuseau": "Lune/Mer"}, statut=422)


@pytest.mark.couvre("M18.3")
def test_erreurs_propres_separees_du_reglage(cam):
    f = cam.op("M18.1", ORIGINE)["code"]
    cam.op("M18.2", RETARD, f)
    comp = [{"type": "precision", "min": 0, "max": 1, "hypothese": True}, *({"type": t, "min": 0, "max": 0, "hypothese": True} for t in ("derive", "latence", "arrondi"))]
    r = cam.op("M18.3", {"composantes": comp, "export_corrige": "non", "hypothese": True}, f)
    assert r["etat_operation"] == "realisee"
    s = r["sections"]["3"]["sortie"]
    assert s["reglage_commun"] == {"min": 165, "max": 195}
    assert s["table"][0]["max_s"] == 76066
    # L'erreur propre à chaque lecture subsiste dans un écart, pas le réglage commun.
    d = cam.op("M18.5", {"paires": [{"premiere": "a", "seconde": "b"}]}, f)["sections"]["5"]["sortie"]["differences"][0]
    assert (d["min"], d["max"]) == (59, 61)
    r = cam.op("M18.3", {"composantes": comp, "export_corrige": "oui", "citation": "S001@1:L05"}, f)
    assert r["sections"]["3"]["sortie"]["table"][0]["heure_min"] == "21 h 04 min 30 s"


@pytest.mark.limite("M18.3")
def test_erreurs_non_bornees_et_export_inconnu(cam):
    f = cam.op("M18.1", ORIGINE)["code"]
    cam.op("M18.3", {"export_corrige": "inconnu"}, f, statut=409)
    cam.op("M18.2", RETARD, f)
    r = cam.op("M18.3", {"composantes": [{"type": "latence", "connue": False}], "export_corrige": "inconnu"}, f)
    assert r["etat_operation"] == "partielle"
    s = r["sections"]["3"]["sortie"]
    assert s["table"][0]["min_s"] - s["variante_deja_corrigee"][0]["min_s"] == 165
    cam.op("M18.3", {"export_corrige": "oui", "hypothese": True}, f, statut=422)


def point(nom, aff, ref, cit):
    return {"nom": nom, "affichage": aff, "reference_min": ref, "reference_max": ref, "citation": cit}


@pytest.mark.couvre("M18.4")
def test_periodes_de_calibration(cam):
    f = cam.op("M18.1", ORIGINE)["code"]
    cam.op("M18.2", RETARD, f)
    avant, apres = point("sirène", "20 h 57", "21 h", "S001@1:L04"), point("essai", "21 h 57", "22 h", "S001@1:L06")
    r = cam.op("M18.4", {"points": [avant, apres]}, f)
    assert r["etat_operation"] == "realisee"
    s = r["sections"]["4"]["sortie"]
    assert [(p["min"], p["max"]) for p in s["periodes"]] == [(180, 180)]                        # resserré par les deux contrôles
    assert s["controles_independants"] == 2
    r = cam.op("M18.4", {"points": [avant, apres, point("minuit", "23 h 50", "24 h", "S001@1:L07")]}, f)
    p = r["sections"]["4"]["sortie"]["periodes"]
    assert [x["type"] for x in p] == ["stable", "transition", "stable"]
    assert (p[1]["min"], p[1]["max"]) == (180, 600)


@pytest.mark.limite("M18.4")
def test_calibration_contredite_ou_non_independante(cam):
    f = cam.op("M18.1", ORIGINE)["code"]
    cam.op("M18.2", RETARD, f)
    assert "contredisent" in cam.op("M18.4", {"points": [point("z", "21 h", "22 h", "S001@1:L04")]}, f, statut=422)["erreur"]["message"]
    r = cam.op("M18.4", {"points": [point("x", "20 h 57", "21 h", "S001@1:L04"), point("y", "20 h 58", "21 h 01", "S001@1:L04")]}, f)
    assert r["etat_operation"] == "partielle"
    assert r["sections"]["4"]["sortie"]["controles_independants"] == 1
    assert r["sections"]["4"]["sortie"]["non_encadrees"] == ["a", "b"]


def test_evenement_suit_la_calibration(cam):
    r = cam.op("M18.1", ORIGINE)
    f = r["code"]
    cam.op("M18.2", RETARD, f)
    e = evenement(cam)
    cam.op("M18.5", {"evenements": [{"evenement": e}]}, f)
    r = cam.op("M18.2", {**RETARD, "ecart_min": "100", "ecart_max": "120"}, f)
    assert r["sections"]["2"]["sortie"]["evenements_recalcules"][0]["evenement"] == e
    assert cam.get(f"/objects/{e}")["donnees"]["min_s"] == "75970"
    etats = {x["operation"]: x["etat"] for x in cam.get("/operations")}
    assert etats["M18.5"] == "a_reexaminer"
    assert etats["M18.1"] == "realisee"
