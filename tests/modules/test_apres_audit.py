"""Non-régression des défauts relevés par la relecture contradictoire."""
import pytest

from tests.modules.outils import assertion, hypothese


@pytest.mark.transversal("Q12")
def test_nuit_du_changement_d_heure(client):
    """De 1 h à 4 h légales, la nuit du 25 au 26 octobre 2014 dure quatre heures réelles, celle du 30 mars deux heures."""
    client.importer("a.txt", "L01 — vu à 1 h.\nL02 — vu à 4 h.\nL03 — vu à 2 h 30.")
    for origine, attendu in (("2014-10-26T00:00:00+02:00", 14400), ("2014-03-30T00:00:00+01:00", 7200), ("2014-06-10T00:00:00+02:00", 10800)):
        e = client.op("M19.1", {"origine": origine, "actions": [{"libelle": f"vu {h}", "debut_min": h, "debut_max": h, "citation": c} for h, c in (("1 h", "S001@1:L01"), ("4 h", "S001@1:L02"))]})["crees"]
        a, b = (client.get(f"/objects/{x}")["donnees"] for x in e)
        assert int(b["min_s"]) - int(a["min_s"]) == attendu
        f = client.op("M20.1", {"origine": origine, "depart": {"min": "1 h", "max": "1 h", "hypothese": True}, "arrivee": {"min": "4 h", "max": "4 h", "hypothese": True}, "duree": {"min": str(attendu), "libre": True, "hypothese": True}})["code"]
        client.op("M20.2", {}, f)
        s = client.op("M20.3", {}, f)
        assert s["sections"]["3"]["sortie"]["verdict"] == "compatible" and s["sections"]["2"]["sortie"]["heures"] == ["4 h 00", "4 h 00"]
    # Ambiguë : la fenêtre garde les deux lectures. Inexistante : refus.
    r = client.op("M19.1", {"origine": "2014-10-26T00:00:00+02:00", "actions": [{"libelle": "vu", "debut_min": "2 h 30", "debut_max": "2 h 30", "citation": "S001@1:L03"}]})
    d = client.get(f"/objects/{r['crees'][0]}")["donnees"]
    assert (d["min_s"], d["max_s"]) == ("9000", "12600") and any("existe deux fois" in x for x in r["alertes"])
    client.op("M19.1", {"origine": "2014-03-30T00:00:00+01:00", "actions": [{"libelle": "vu", "debut_min": "2 h 30", "debut_max": "2 h 30", "citation": "S001@1:L03"}]}, statut=422)


def test_dernier_contact_suit_l_horloge(client):
    client.importer("a.txt", "L01 — contact vu à 21 h 06.\nL02 — contact filmé à 21 h 04 min 30 s, caméra en retard.")
    h = client.op("M18.1", {"nom": "caméra", "date": "2014-06-12", "fuseau": "Europe/Paris", "lectures": [{"cle": "b", "affichage": "21 h 04 min 30 s", "libelle": "filmé", "citation": "S001@1:L02"}]})
    hor = h["crees"][0]
    e = client.op("M19.1", {"origine": "2014-06-12T21:00:00+02:00", "actions": [{"libelle": "vu", "debut_min": "21 h 06", "debut_max": "21 h 06", "citation": "S001@1:L01"},
                            {"libelle": "filmé", "debut_min": "21 h 04 min 30 s", "debut_max": "21 h 04 min 30 s", "citation": "S001@1:L02", "horloge": hor}]})["crees"]
    client.op("M18.2", {"sens": "retarde", "ecart_min": "2 min", "ecart_max": "3 min", "hypothese": True}, h["code"])
    f = client.op("M12.1", {"aucune_documentee": True})["code"]
    s = client.op("M12.2", {"points": [{"genre": "contact_direct", "evenement": x, "citation": f"S001@1:L0{i}"} for i, x in enumerate(e, 1)]}, f)["sections"]["2"]["sortie"]
    assert s["reperes"]["dernier_contact_direct"] == [e[1]] and [p["min"] for p in s["points"]] == ["360", "390"]


def test_corpus_de_reference_anterieur(client):
    client.importer("c.txt", "L01 — au vieux port"), client.importer("t.txt", "L01 — au vieux port et ailleurs"), client.importer("u.txt", "L01 — rien du tout ici")
    f = client.op("M31.1", {"cible": "S001@1:L01", "suites": ["au vieux port"], "exploratoire": False, "date_cible": "1984-10"})["code"]
    t = lambda s, d, g="reference": {"source": s, "groupe": g, "origine": "verifiee", "date": d, "genre": "lettre", "langue": "fr"}  # noqa: E731
    assert "postérieur" in client.op("M31.2", {"textes": [t("S002", "2020")]}, f, statut=422)["erreur"]["message"]
    r = client.op("M31.2", {"textes": [t("S002", "1984"), t("S003", "2020", "temoin_exterieur")]}, f)   # même année : ordre non établi
    assert r["etat_operation"] == "partielle" and "S002" in r["sections"]["2"]["motif"]
    assert client.op("M31.2", {"textes": [t("S002", "1983"), t("S003", "2020", "temoin_exterieur")]}, f)["etat_operation"] == "realisee"


def test_consommation_suit_les_dates(client):
    client.importer("r.txt", "L01 — veste 1, prélèvement 1a, fraction 1a1")
    n = lambda i, niv, p, c: {"id": i, "niveau": niv, "parent": p, "libelle": f"élément {i}", "cotes": {"labo": c}, "citation": "S001@1:L01"}  # noqa: E731
    f = client.op("M33.1", {"noeuds": [n("o", "objet", None, "1"), n("p", "prelevement", "o", "1a"), n("fr", "fraction", "p", "1a1")]})["code"]
    client.op("M33.3", {"references": [{"id": r, "rapport": "S001@1:L01", "cote_citee": c, "organisme": "labo", "affectations": [a]} for r, c, a in (("rp", "1a", "p"), ("rf", "1a1", "fr"))]}, f)
    x = lambda i, r, d, c: {"id": i, "reference": r, "execute_le": d, "consommation": c}  # noqa: E731
    client.op("M33.4", {"examens": [x("e2", "rp", "2010", "totale"), x("e1", "rp", "2008", "partielle")]}, f)          # saisi dans le désordre
    client.op("M33.4", {"examens": [x("e2", "rp", "2010", "totale"), x("e3", "rf", "2015", "partielle")]}, f, statut=422)
    assert "à cette précision" in " ".join(client.op("M33.4", {"examens": [x("e2", "rp", "2010", "totale"), x("e4", "rp", "2010-05", "nulle")]}, f)["alertes"])


def test_contribution_seule_ne_donne_pas_d_activite(client):
    client.importer("r.txt", "L01 — Contribution possible de la personne à un mélange.\nL02 — Le dépôt par contact direct n'est pas exclu.")
    f = client.op("M34.1", {"conclusion": "S001@1:L01", "texte": "Contribution possible de la personne à un mélange", "echantillon": "E1"})["code"]
    d = {"champ": "activite", "conclusion": "a manipulé l'objet", "citation": "S001@1:L01"}
    client.op("M34.2", {"distinctions": [d]}, f, statut=422)
    s = client.op("M34.2", {"distinctions": [{"champ": "mode_de_depot", "conclusion": "contact direct non exclu", "citation": "S001@1:L02"}]}, f)["sections"]["2"]["sortie"]
    assert s["champs"]["mode_de_depot"]["etat"] == "traité par le rapport" and s["champs"]["activite"]["etat"] == "indéterminé"


def test_demande_d_archives_dans_l_ordre(client):
    from tests.modules.test_m45_m46 import DEP, DOC
    f = client.op("M46.1", DEP)["code"]
    client.op("M46.2", DOC, f), client.op("M46.3", {"demande_minimale": "une page", "replis": ["inventaire"]}, f), client.op("M46.4", {"objet_neutre": "Recherche documentaire"}, f)
    client.op("M46.5", {"etape": "reponse_recue", "date": "2026-02-01", "reponse": "copie"}, f, statut=409)
    client.op("M46.5", {"etape": "envoyee_par_le_responsable", "date": "2099-01-01"}, f, statut=422)
    client.op("M46.5", {"etape": "envoyee_par_le_responsable", "date": "2026-01-10"}, f)
    client.op("M46.5", {"etape": "reponse_recue", "date": "2026-01-02"}, f, statut=422)
    assert client.op("M46.5", {"etape": "reponse_recue", "date": "2026-02-01", "reponse": "copie"}, f)["etat_operation"] == "realisee"


def test_localisation_trop_precise_refusee(client):
    from tests.modules.test_m27_m28 import DIS
    client.importer("j.txt", "L01 — 03:10 SYNC terminal=T1 compte=C1, zone nord.\nL02 — SYNC : automatique.")
    f = client.op("M27.1", {"brut": "S001@1:L01", "systeme": "messagerie", "champ": "SYNC"})["code"]
    client.op("M27.3", DIS, f)
    for z in ("12 rue des Lilas", "48.85661, 2.35222", "domicile de P1"):
        client.op("M27.4", {"zone": z, "incertitude": "3 km", "citation": "S001@1:L01"}, f, statut=422)
    client.op("M27.4", {"zone": "zone nord", "incertitude": "3 km", "citation": "S001@1:L01"}, f)


def test_une_personne_ne_fait_pas_deux_lectures(client, compte):
    b = compte()
    client.envoyer("PUT", "/members", {"login": b.login, "role": "analyste"})
    b.case = client.case
    client.importer("a.txt", "L01 — La lampe est allumée.")
    f = client.op("M43.1", {"sources": ["S001"], "question": "Que dit chaque passage ?"})["code"]
    rel = [{"citation": "S001@1:L01", "lecture": "lampe allumée"}]
    for rang, qui in (("premiere", client.login), ("seconde", b.login)):
        client.op("M43.2", {"rang": rang, "lecteur": qui, "releves": rel}, f)
    s = client.op("M43.3", {"a_vu_les_conclusions": False}, f)
    assert s["sections"]["3"]["sortie"]["statut"] == "exposition_inconnue" and "même personne" in s["sections"]["3"]["motif"]


def test_detail_masque_absent_de_toute_la_requete(client):
    """Masquer un passage masque aussi l'assertion qui le reformule, les fiches et le nom de branche du lecteur aveugle."""
    from tests.agents.outils import Observateur, lancer, vider
    client.importer("a.txt", "L01 — La personne souffre de NARVALITE aiguë.\nL02 — La lampe est allumée.", droit="autorise")
    assertion(client, "S001@1:L01", "Un trouble QUOKKA est rapporté")
    assertion(client, "S001@1:L02", "La lampe est allumée")
    client.op("M02.3", {"masques": [{"ref": "S001@1:L01", "nature": "autre"}]})
    with Observateur() as o:
        lancer(client, "/CONFRONTER", branche="la_silhouette_est_R")
        vider()
    t = o.texte()
    assert o.requetes and "NARVALITE" not in t and "QUOKKA" not in t and "lampe est allumée" in t
    assert "silhouette" not in o.texte("R14")


def test_proposition_hors_lot_refusee(client):
    """Même refus que l'élément existe ou non : une proposition ne sert pas à sonder le dossier."""
    from backend.agents import contrat
    from backend.agents.contexte import objets_de
    from tests.agents.test_agents import _contexte, _sortie
    assert objets_de({"h": "H01", "x": ["A001", "texte H01", {"E002": 1}], "cote": "F12", "fiche": "M20-01"}) == ["H01", "A001", "E002", "M20-01"]
    client.importer("a.txt", "l1 : la barque part à 21 h 07.", droit="autorise")
    hypothese(client, "jamais fournie")
    db, ctx, x = _contexte(client, ops=("M09.5",))
    try:
        for code in ("H01", "H77"):
            lu = contrat.lire(_sortie(prop={"operation_id": "M09.5", "entree": {"famille": code}, "source_spans": []}, completed_operations=[], outcome="partial"), x, ["M09.5"])
            assert contrat.valider(ctx, x, ["M09.5"], lu, {})[0].erreurs[-1] == f"Élément absent du lot : {code}."
    finally:
        db.rollback()
        db.close()
