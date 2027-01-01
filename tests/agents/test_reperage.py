"""Repérage des noms et identifiants, sur des textes inventés. Les seuils gardent le niveau mesuré ; ils ne promettent rien sur un vrai dossier."""
import pytest

from backend.agents import reperage
from backend.agents.reperage import motif_nom, proposer, reduire, reperer
from backend.documents.recherche import sans_accent

from .corpus_noms import TEXTES, attendus, nettoyer


def vus(t, *a):
    return {x.affiche: x.genre for x in reperer([(f"l{i}", x) for i, x in enumerate(t.split("\n"), 1)], *a)}


def manques(texte):
    """Données attendues dont il reste au moins trois lettres ou chiffres une fois tous les termes trouvés retirés."""
    clair = nettoyer(texte)
    for x in sorted(vus(clair), key=len, reverse=True):
        for m in reversed(list(motif_nom(x).finditer(sans_accent(clair)))):
            clair = clair[:m.start()] + "#" * (m.end() - m.start()) + clair[m.end():]
    return [v for d, f, v in attendus(texte) if sum(c.isalnum() for c in clair[d:f]) >= 3]


def test_rappel_mesure_sur_le_corpus():
    total, rates = sum(len(attendus(t)) for t in TEXTES.values()), [x for t in TEXTES.values() for x in manques(t)]
    # 53 sur 57 le 01/01/2027. Ce qui passe est connu : noms en minuscules sans indice, mots courants en tête de phrase, nom coupé par la lecture du scan.
    assert set(rates) <= {"mathurin delcroze", "bixente", "Maison", "Sch neider"} and total - len(rates) >= 53


def test_bruit_mesure_sur_le_corpus():
    faux = [v for t in TEXTES.values() for v in vus(nettoyer(t)) if not set(reduire(v).split()) & set(" ".join(reduire(a) for _, _, a in attendus(t)).split())]
    assert len(faux) <= 3, faux


@pytest.mark.parametrize("phrase,attendu", [
    ("Hier, Kerbrat est sorti.", "Kerbrat"), ("Vu KERBRAT, Loïc, au port.", "KERBRAT, Loïc"), ("Chez Mme de La Tourette.", "La Tourette"),
    ("Avec Jean d'Alincourt.", "Jean d'Alincourt"), ("M. Petit dort.", "Petit"), ("on a vu m. kerbrat dehors", "kerbrat"), ("J.-P. Kerbrat signe.", "J.-P. Kerbrat"),
    ("Solène dort. On réveille Solène.", "Solène"), ("Le témoin Ibn Battal parle.", "Ibn Battal"),
])
def test_noms(phrase, attendu):
    assert reduire(attendu) in {reduire(x) for x in vus(phrase)}


@pytest.mark.parametrize("phrase,genre", [
    ("Joindre le 06 00 11 22 33.", "telephone"), ("Joindre le +33 (0)6 00 11 22 33.", "telephone"), ("Joindre le 0600112233", "telephone"), ("Écrire à a.b-c@exemple.fr", "courriel"),
    ("au 3 rue des lilas", "adresse"), ("près du quai Branly-Nord", "adresse"), ("58000 Nevers", "adresse"), ("IBAN FR7630004000031234567890143", "identifiant"),
    ("NIR 1 59 08 2A 155 002 11", "identifiant"), ("immatriculé AB-123-CD", "identifiant"), ("immatriculé 1234 XY 58", "identifiant"), ("compte @loic_k", "compte"),
])
def test_formes(phrase, genre):
    assert genre in vus(phrase).values()


def test_textes_ordinaires_sans_alerte():
    assert vus("La barque part à 21 h 07.\nLe quai est vide.\nLe 01.02.2003 21 h 30, rien.\nP-01 a vu P-02, S001@1:L02, M09.1, RUN-01.\n"
               "PROCÈS-VERBAL DE CONSTATATIONS\nDit-il vrai ? C'est-à-dire non. Cela coûte 10000 Euros. Page 3, article 12.") == {}


def test_passages_nombre_et_termes_ecartes():
    (x,) = reperer([("S001@1:l1", "Avec Kerbrat."), ("S002@1:l4", "Sans KERBRAT.")])
    assert x.nombre == 2 and [p["ref"] for p in x.passages] == ["S001@1:l1", "S002@1:l4"] and "Sans KERBRAT" in x.passages[1]["extrait"]
    # Une déclaration vaut pour le terme entier : ni pour une partie, ni pour une expression plus longue.
    t = "Le musée Jean Kerbrat ouvre. Avec Kerbrat. Avec Paul Kerbrat."
    assert set(vus(t, {reduire("jean kerbrat")})) == {"Kerbrat", "Paul Kerbrat"}


def test_une_partie_d_un_nom_code_est_cherchee_en_minuscules():
    assert vus("on a vu kerbrat dehors") == {} and vus("on a vu kerbrat dehors", (), ["Jean Kerbrat"]) == {"kerbrat": "nom"}


def test_codes_proposes():
    p = proposer([("Jean Kerbrat", "nom"), ("KERBRAT", "nom"), ("Paul Tosti", "nom"), ("06 00 11 22 33", "telephone"), ("+33 6 00 11 22 33", "telephone")], [])
    assert p["Jean Kerbrat"] == p["KERBRAT"] != p["Paul Tosti"] and p["06 00 11 22 33"] == p["+33 6 00 11 22 33"] == "T-01"
    p = proposer([("Jean Kerbrat", "nom"), ("Anne Kerbrat", "nom"), ("Kerbrat", "nom")], [])
    assert len(set(p.values())) == 3   # deux personnes possibles : aucun rapprochement d'office
    assert proposer([("Kerbrat", "nom")], [("Jean Kerbrat", "P-07")]) == {"Kerbrat": "P-07"} and proposer([("Tosti", "nom")], [("Jean Kerbrat", "P-07")]) == {"Tosti": "P-08"}


def test_meme_reduction_que_la_recherche():
    t = "Œuvre d’Élodie NGUYỄN, Čapek ÿ ß"
    assert reperage.sans_accent(t) == sans_accent(t)
