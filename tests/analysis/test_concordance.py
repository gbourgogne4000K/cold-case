"""Renvoi écrit dans un énoncé et présence de ses mots dans le passage cité. Phrases inventées."""
import pytest

from backend.analysis import concordance as c


@pytest.mark.parametrize(("enonce", "cite", "passage", "refuse"), [
    ("La barque part (l2)", ("l8", "l8"), "Le quai est vide.", "l2"),
    ("La barque part (l2).", ("l2", "l2"), "La barque part.", None),
    ("La barque part (l2-l5)", ("l2", "l8"), "La barque part.", None),
    ("La barque part (l2, l9)", ("l2", "l8"), "La barque part.", "l9"),
    ("l2 : la barque part", ("l8", "l8"), "Le quai est vide.", "l2"),
    ("La barque part, ligne 2", ("l8", "l8"), "Le quai est vide.", "2"),
    ("La barque part (lignes 2 à 4)", ("l8", "l8"), "Le quai est vide.", "2"),
    ("La barque part (voir S001@1:l2)", ("l8", "l8"), "Le quai est vide.", "l2"),
    ("La barque part (L02)", ("L08", "L08"), "Le quai est vide.", "L02"),
    ("La barque part (p. 3)", ("p5", "p5"), "Le quai est vide.", "3"),
    ("La barque part (page 5)", ("p5", "p5"), "La barque part.", None),
    # Ce qui ressemble à un renvoi et n'en est pas un.
    ("Le témoin prend la ligne 4 du métro", ("l8", "l8"), "J'ai pris la ligne quatre du métro.", None),
    ("L'annonce paraît en page 3", ("l8", "l8"), "Annonce parue en page 3 du journal.", None),
    ("La fracture touche une vertèbre (L2)", ("l8", "l8"), "Fracture de la deuxième lombaire.", None),
    ("La personne (P1) sort", ("p5", "p5"), "La personne sort.", None),
    ("Le détail est à la ligne 4 de la page", ("p5", "p5"), "Un tableau.", None),
])
def test_renvoi_different(enonce, cite, passage, refuse):
    r = c.renvoi_different(enonce, *cite, passage)
    assert (r is None) if refuse is None else (r is not None and refuse in r)


@pytest.mark.parametrize(("texte", "attendus"), [
    ("vingt et une heures trente", {21, 30}), ("quatre-vingt-dix-sept pas", {97}), ("deux cent douze mètres", {212}), ("mille neuf cent soixante-trois", {1963}),
    ("21 h 07", {21, 7}), ("1 500 francs", {1500}), ("deux ou trois hommes", {2, 3}), ("huit heures du soir", {8, 20}), ("une porte", set()), ("soixante-dix-huit", {78}), ("la troisième fenêtre", {3})])
def test_nombres_en_chiffres_ou_en_lettres(texte, attendus):
    assert attendus <= c.nombres(texte) and (attendus or not c.nombres(texte))


@pytest.mark.parametrize(("enonce", "passage"), [
    ("Une barque part du quai", "Les barques partaient une à une."),
    ("Il y avait 21 personnes", "Ils étaient vingt et un."),
    ("Le témoin a vu un homme", "Je voyais quelqu'un au loin."),
    ("Les volets étaient clos", "The shutters were closed when she came home."),
    ("La porte était ouverte", "Oui."),
    ("Le témoin ne se rappelle pas l'heure", "Je ne sais plus."),
    ("Le départ a lieu à 20 h", "On est sorti à huit heures du soir."),
    ("R franchit le seuil", "R est passé."),
    ("Ok", "Le quai est vide."),
    ("Ставни были закрыты", "Ставни закрыты с вечера."),
])
def test_pas_de_fausse_alerte(enonce, passage):
    assert not c.sans_appui(enonce, passage)


@pytest.mark.parametrize(("enonce", "passage"), [
    ("La barque part à 21 h 07", "Fait à la mairie, le greffier."), ("Une lanterne brûle sur le quai", "Le chien dormait dans la cour."), ("Le gardien possède trois clés", "")])
def test_enonce_sans_rapport(enonce, passage):
    assert c.sans_appui(enonce, passage)


def test_traduction_et_question_comptent_dans_le_passage():
    assert c.sans_appui("La barque part", "Elle quitte le bord.")
    assert not c.sans_appui("La barque part", "Elle quitte le bord.", "La barque a-t-elle bougé ?")
