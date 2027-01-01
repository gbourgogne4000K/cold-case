"""Une prédiction gelée, ou dont le résultat est connu, ne redevient jamais une prédiction d'avant résultat."""
import pytest

from tests.domain.test_droits_et_gel import geler, membre, prediction
from tests.modules.outils import objet

ISSUES = {"si_favorable": "ouvrir la marche", "si_defavorable": "fermer la marche", "si_inexploitable": "garder ouvert"}


def reecrire(u, f, critere, statut):
    u.op("M39.2", {"support": "registre", "zone": "L1", "periode": "soir", "critere": critere, "facteurs_inutilisables": ["illisible"]}, f)
    return u.op("M39.3", ISSUES, f, statut=statut)


def etat(c, t):
    o = c.get(f"/objects/{t}")
    return o["etat"], o["donnees"]["qualification"], o["donnees"]["critere_lecture"], o["donnees"]["retour"]


def reviser(u, t, statut=201, etat=None, **champs):
    o = u.get(f"/objects/{t}")
    return u.post(f"/objects/{t}/revisions", {"donnees": {**o["donnees"], **champs}, "rev_base": o["rev"], "motif": "retouche", "etat": etat}, statut=statut)


def test_m39_ne_reecrit_pas_un_test_gele_pour_un_analyste(client, compte):
    f, t = prediction(client)
    client.op("M39.3", ISSUES, f)            # seconde saisie : la section se recalcule désormais
    geler(client, f)
    a, avant = membre(client, compte, "analyste"), client.get(f"/objects/{t}")
    reecrire(a, f, "seuil 180 s", 403)
    assert any("responsable" in x for x in a.post(f"/fiches/{f}/recalcul", {"motif": "rejeu"})["erreurs"].values())
    assert client.get(f"/objects/{t}") == avant
    # Le responsable le peut : c'est une décision, marquée rétrospective.
    assert reecrire(client, f, "seuil 180 s", 200)["sections"]["3"]["sortie"]["qualification"] == "retrospective"
    assert etat(client, t) == ("gele", "retrospective", "seuil 180 s", None)


def test_recalcul_sans_changement_laisse_le_gel_intact(client):
    f, t = prediction(client)
    client.op("M39.3", ISSUES, f)            # seconde saisie : la section se recalcule désormais
    geler(client, f)
    avant = client.get(f"/objects/{t}")
    assert client.post(f"/fiches/{f}/recalcul", {"motif": "rejeu"})["erreurs"] == {} and client.get(f"/objects/{t}") == avant


@pytest.mark.parametrize("issue", ["favorable", "inexploitable"])
def test_m39_ne_reecrit_rien_apres_le_resultat(client, compte, issue):
    f, t = prediction(client)
    geler(client, f)
    client.post(f"/tests/{t}/resultat", {"issue": issue, "retour": "le registre montre 180 s"})
    avant = client.get(f"/objects/{t}")
    for u in (membre(client, compte, "analyste"), client):
        reecrire(u, f, "seuil 180 s", 422)
    assert client.get(f"/objects/{t}") == avant


def test_regel_apres_resultat_est_retrospectif(client, compte):
    f, t = prediction(client)
    geler(client, f)
    client.post(f"/tests/{t}/resultat", {"issue": "defavorable", "retour": "le registre montre 180 s"})
    a = membre(client, compte, "analyste")
    reviser(a, t, 403, critere_lecture="seuil 180 s", retour=None)
    reviser(client, t, 422, retour="le registre montre 90 s")
    n = reviser(client, t, critere_lecture="seuil 180 s", retour=None, etat="brouillon")
    assert n["donnees"]["qualification"] == "retrospective" and n["donnees"]["retour"] == "le registre montre 180 s"
    reviser(client, t, qualification="prospective")
    g = client.post(f"/tests/{t}/freeze")
    assert g["qualification"] == "retrospective" and "résultat" in g["motif_qualification"]


def test_regel_sans_retouche_est_retrospectif(client):
    """Rouvrir puis regeler à l'identique : le contenu n'a pas bougé, mais le résultat était connu."""
    f, t = prediction(client)
    geler(client, f)
    client.post(f"/tests/{t}/resultat", {"issue": "favorable", "retour": "le registre montre 180 s"})
    reviser(client, t, etat="brouillon")
    assert client.post(f"/tests/{t}/freeze")["qualification"] == "retrospective"


def test_meme_question_sous_un_autre_code_apres_le_resultat(client):
    f, t = prediction(client)
    geler(client, f)
    client.post(f"/tests/{t}/resultat", {"issue": "favorable", "retour": "le registre montre 180 s"})
    f2, _ = prediction(client, support="autre support")
    g = geler(client, f2)
    assert g["qualification"] == "retrospective" and t in g["motif_qualification"]


def test_retrospectif_ne_redevient_pas_prospectif(client):
    f, t = prediction(client)
    client.op("M39.4", {"resultat_deja_connu": True}, f)
    client.post(f"/tests/{t}/resultat", {"issue": "inexploitable", "retour": "rien de lisible"})
    reviser(client, t, etat="brouillon", qualification="prospective")
    assert reecrire(client, f, "autre critère", 200)["sections"]["3"]["sortie"]["qualification"] == "retrospective"
    assert etat(client, t) == ("brouillon", "retrospective", "autre critère", "rien de lisible")


def test_resultat_saisi_dans_un_brouillon(client):
    """Un retour écrit à la main vaut résultat connu, même effacé avant le gel."""
    prediction(client)
    t = objet(client, "T", {"hypotheses": ["H01", "H02"], "question": "Autre question ?", "critere_lecture": "lecture", "si_favorable": "a", "si_defavorable": "b", "si_inexploitable": "c"})
    reviser(client, t, retour="180 s")
    reviser(client, t, retour=None)
    assert client.post(f"/tests/{t}/freeze")["qualification"] == "retrospective"


def test_un_resultat_signale_la_fiche_a_relire(client):
    """Geler ne remet rien en cause. Recevoir la réponse, si : la fiche qui portait l'attente est à relire."""
    f, t = prediction(client)
    client.op("M39.3", ISSUES, f)
    geler(client, f)
    assert not client.get(f"/objects/{f}")["a_reexaminer"]
    client.post(f"/tests/{t}/resultat", {"issue": "favorable", "retour": "le registre montre 180 s"})
    assert client.get(f"/objects/{f}")["a_reexaminer"]
