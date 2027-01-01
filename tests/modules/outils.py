"""Raccourcis de montage partagés par les tests de modules. Ils passent tous par l'API."""


def assertion(c, ref: str, enonce: str, nature="declaration", famille=None, **attr) -> str:
    f = c.op("M09.1", {"citation": ref})["code"]
    c.op("M09.2", {"propositions": [{"enonce": enonce}]}, f)
    c.op("M09.3", {"codages": [{"rang": 1, "nature": nature}]}, f)
    c.op("M09.4", {"attributs": [{"rang": 1, "polarite": "affirmative", "certitude": "approximative", **attr}]}, f)
    return c.op("M09.5", {"famille": famille}, f)["crees"][0]


def objet(c, categorie: str, donnees: dict, **kw) -> str:
    """Objet créé par le dépôt quand le module qui le produit n'est pas le sujet du test."""
    import uuid

    from backend.domain.contexte import Ctx
    from backend.storage import depot
    from backend.storage.base import transaction
    from backend.storage.models import Case
    with transaction() as db:
        return depot.creer(Ctx(db, db.get(Case, uuid.UUID(c.case)), None, "responsable"), categorie, donnees, **kw).code


def oublier(case: str) -> None:
    """Retire de la base d'essai un dossier volontairement altéré : le contrôle global de sauvegarde porte sur tous les dossiers."""
    from sqlalchemy import text

    from backend.storage.base import transaction
    with transaction() as db:
        db.execute(text("delete from cases where id = :c"), {"c": case})


def hypothese(c, proposition: str) -> str:
    return objet(c, "H", {"question": "Question d'essai ?", "proposition": proposition}, etat="ouverte")


def test_t(c, hs=("H01", "H02")) -> str:
    return objet(c, "T", {"hypotheses": list(hs), "question": "Annexe ?", "critere_lecture": "lecture", "si_favorable": "a", "si_defavorable": "b", "si_inexploitable": "c"})


test_t.__test__ = False


def couvrir(c, appuis=()) -> str:
    """Remplit la couverture de l'affaire et deux arbres de scénarios, quand la synthèse finale n'est pas gênée par autre chose dans le test."""
    from backend.modules.x07_couverture import SUJETS
    lignes = [{"sujet": s, "abandon": "aucune pièce du dossier n'en parle"} for s in SUJETS if s not in ("actes", "acces")]
    code = c.op("X07.1", {"lignes": [*lignes, *({"sujet": s, "question": "Que s'est-il passé ?", "scenario": True, "appuis": list(appuis)} for s in ("actes", "acces"))]})["code"]
    for s in ("actes", "acces"):
        c.op("M37.1", {"question": f"Essai {s} ?", "proposition": "Une explication", "contraire": "L'autre explication", "objet": "objet", "lieu": "lieu", "periode": "soir", "sujet": s})
    return code
