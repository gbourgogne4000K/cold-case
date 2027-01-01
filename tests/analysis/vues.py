"""Contrôle des blocs de vue contre le format de docs/contrats.md. Utilisé par les recettes M17 à M24."""
REQUIS = {
    "citation": {"ref", "texte"}, "texte": {"paragraphes"}, "liste": {"elements"}, "tableau": {"colonnes", "lignes"}, "frise": {"origine", "unite", "pistes"},
    "graphe": {"noeuds", "aretes"}, "matrice": {"lignes", "colonnes", "cellules"}, "comparaison": {"gauche", "droite"}, "plan": {"unite", "niveaux", "points", "segments", "zones"},
    "coupe": {"unite", "oeil", "cible", "obstacles", "resultat"}, "scene3d": {"unite", "oeil", "cible", "volumes", "lignes", "mention"}, "bandes": {"unite", "total", "pistes"},
    "calcul": {"code", "entrees", "resultat", "phrase"}}


def _cellule(c):
    assert c is None or isinstance(c, (str, int)) or (isinstance(c, dict) and ("ref" in c or {"etat", "texte"} <= set(c))), c


def verifier_vues(blocs, *attendus):
    """Chaque bloc respecte son format, et les types attendus sont présents."""
    assert set(attendus) <= {b["type"] for b in blocs}, [b["type"] for b in blocs]
    for b in blocs:
        assert b["titre"]
        assert REQUIS[b["type"]] <= set(b), b
        if b["type"] == "tableau":
            for li in b["lignes"]:
                assert len(li) == len(b["colonnes"]), b
                for c in li:
                    _cellule(c)
        elif b["type"] == "matrice":
            assert len(b["cellules"]) == len(b["lignes"])
            assert all(len(li) == len(b["colonnes"]) and all({"etat", "texte"} <= set(c) for c in li) for li in b["cellules"])
        elif b["type"] == "frise":
            assert all({"libelle", "min", "max"} <= set(e) for p in b["pistes"] for e in p["elements"])
        elif b["type"] == "graphe":
            ids = {n["id"] for n in b["noeuds"]}
            assert all({a["de"], a["vers"]} <= ids for a in b["aretes"])
        elif b["type"] == "comparaison":
            verifier_vues(b["gauche"]["blocs"])
            verifier_vues(b["droite"]["blocs"])
        elif b["type"] == "scene3d":
            assert b["mention"] == "Illustration, pas une observation"
        elif b["type"] == "calcul":
            assert b["code"].startswith("CALC")
