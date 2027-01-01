"""X03 • Rapprocher des fragments de documents différents, sans fusionner d'entités ni chercher de personne."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.analysis import fragments as moteur
from backend.domain import pistes
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

C = {"widget": "citation"}


class Fragment(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant court")
    citation: str = Field(title="Passage ou image", json_schema_extra=C)
    lecture: str = Field(min_length=2, title="Fragment exact", description="? pour un caractère inconnu, * pour un nombre inconnu de caractères")
    variantes: list[str] = Field(default=[], title="Autres lectures possibles", description="Par exemple une autre lecture OCR")
    genre: Literal["reference", "lot", "cote", "mesure", "date", "identifiant_objet"] = Field(title="Ce que c'est")
    zone: str | None = Field(None, title="Zone de l'image")
    cliche: str | None = Field(None, title="Cliché ou document d'origine", description="Le même nom pour deux recadrages d'un même cliché")
    contraintes: dict[str, str] = Field(default={}, title="Autres indications du même fragment", description="Date, couleur, mesure : mêmes noms que les colonnes du registre")


class Fragments(Entree):
    fragments: list[Fragment] = Field(min_length=1, title="Fragments")


@operation("X03.1", Fragments)
def fragments(op: Op, e: Fragments) -> Sortie:
    if len({f.id for f in e.fragments}) != len(e.fragments):
        raise Invalide("Deux fragments portent le même identifiant.")
    res = []
    for f in e.fragments:
        for t in [f.lecture, *f.variantes]:
            if not re.search(r"[^?*\s]", t):
                raise Invalide(f"{f.id} : un fragment entièrement illisible ne contraint rien.")
            if re.fullmatch(r"[A-ZÉÈÀ][a-zà-ÿ'-]+( [A-ZÉÈÀ][a-zà-ÿ'-]+)+", t.strip()):
                raise Invalide(f"{f.id} : « {t} » ressemble à un nom de personne. Cette recherche ne porte que sur des références, lots, mesures et objets.")
        c = op.citer(f.citation)
        res.append({**f.model_dump(), "citation": c, "lectures": [f.lecture, *f.variantes]})
    groupes: dict[str, list[str]] = {}
    for r in res:
        groupes.setdefault((r["cliche"] or r["citation"]["ref"]).casefold(), []).append(r["id"])
    communs = [g for g in groupes.values() if len(g) > 1]
    return Sortie({"fragments": res, "origines": list(groupes.values()), "origines_distinctes": len(groupes)}, alertes=[f"{', '.join(g)} viennent du même cliché ou passage : une seule origine." for g in communs], titre="Fragments à rapprocher")


class Candidat(Entree):
    code: str = Field(min_length=1, title="Référence complète")
    citation: str = Field(title="Ligne du registre", json_schema_extra=C)
    champs: dict[str, str] = Field(default={}, title="Autres colonnes")


class Registre(Entree):
    nom: str = Field(min_length=3, title="Registre")
    complet: Literal["oui", "non", "inconnu"] = Field(title="Registre complet")
    appui_complet: str | None = Field(None, title="Passage qui l'établit", json_schema_extra=C)
    candidats: list[Candidat] = Field(min_length=1, title="Références")
    criteres_ajoutes: list[str] = Field(default=[], title="Critères ajoutés après un premier essai")


@operation("X03.2", Registre)
def registre(op: Op, e: Registre) -> Sortie:
    op.section(1)
    if e.complet == "oui" and not e.appui_complet:
        raise Invalide("Dire qu'un registre est complet exige le passage qui l'établit.")
    cs = [c.code.strip().upper() for c in e.candidats]
    if len(set(cs)) != len(cs):
        raise Invalide("Une référence figure deux fois dans le registre saisi.")
    res = [{**c.model_dump(), "citation": op.citer(c.citation, c.code)["ref"]} for c in e.candidats]
    if e.appui_complet:
        op.citer(e.appui_complet)
    return Sortie({**e.model_dump(), "candidats": res}, alertes=[] if e.complet == "oui" else ["Registre incomplet ou d'étendue inconnue : une correspondance unique n'y prouve rien."])


class Combiner(Entree):
    meme_identifiant: bool = Field(title="Je suppose que ces fragments décrivent le même identifiant")


@operation("X03.3", Combiner)
def combiner(op: Op, e: Combiner) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    fs = [{k: f[k] for k in ("id", "lectures", "contraintes")} for f in s1["fragments"]]
    cs = [{"code": c["code"], "champs": c["champs"]} for c in s2["candidats"]]
    r = moteur.resoudre(fs, cs)
    code = op.calcul("fragments", moteur.VERSION, {"fragments": fs, "registre": cs, "meme_identifiant": e.meme_identifiant}, r, "Rapprochement de fragments")
    n = len(r["communs"])
    aucun = not any(r["par_fragment"].values())
    return Sortie({"calcul": code, **r, "hypothese": "les fragments décrivent le même identifiant" if e.meme_identifiant else "fragments traités séparément", "retenus": r["communs"] if e.meme_identifiant else [],
                   "restants": n if e.meme_identifiant else None, "origines_distinctes": s1["origines_distinctes"], "criteres_ajoutes": s2["criteres_ajoutes"],
                   "portee": "Rapprochement à contrôler. Il n'établit pas l'identité physique d'un objet."},
                  alertes=(["Aucun candidat : référence absente du registre, ou lecture fautive."] if aucun or e.meme_identifiant and not n else [])
                  + (["Critères ajoutés après exploration : le résultat doit être confirmé ailleurs."] if s2["criteres_ajoutes"] else []))


class Soumettre(Entree):
    explication_ordinaire: str = Field(default="Références voisines d'une même série, ou registre incomplet.", min_length=5, title="Meilleure explication ordinaire")
    controle: str = Field(min_length=5, title="Contrôle qui trancherait", description="Par exemple relire l'original de la photographie")
    document: str = Field(min_length=3, title="Document à relire ou obtenir")
    depositaire: str | None = Field(None, title="Dépositaire")
    hypotheses: list[str] = Field(default=[], title="Hypothèses concernées", json_schema_extra={"widget": "ref:H"})
    decision: str | None = Field(None, title="Décision à réexaminer")


@operation("X03.4", Soumettre)
def soumettre(op: Op, e: Soumettre) -> Sortie:
    s1, s2, s3 = op.section(1), op.section(2), op.section(3)
    ret = s3["retenus"]
    if not ret:
        raise EnAttente("Aucun candidat commun : il n'y a pas de rapprochement à soumettre.")
    if len(ret) == len(s2["candidats"]):
        raise EnAttente("Les fragments n'écartent aucun candidat : il n'y a rien à vérifier.")
    lignes = [c["citation"] for c in s2["candidats"] if c["code"] in ret]
    p = pistes.proposer(op, question=f"Les fragments {', '.join(f['lecture'] for f in s1['fragments'])} désignent-ils {' ou '.join(ret[:5])} ?", premisses=[*(f["citation"]["ref"] for f in s1["fragments"]), *lignes[:5]],
                        documente=[f"{f['citation']['ref']} : « {f['lecture']} »" for f in s1["fragments"]], deduit=[f"{len(ret)} référence(s) sur {s3['volume']} compatibles, si {s3['hypothese']}."],
                        inconnu=["Le lien entre les fragments n'est pas établi.", f"Étendue du registre : {'complet' if s2['complet'] == 'oui' else 'incomplet ou inconnue'}."], actes=["rapprochement de références"], hypotheses=e.hypotheses, decision_anterieure=e.decision,
                        action={"genre": "controler", "libelle": e.controle, "document": e.document, "depositaire": e.depositaire, "point": "lecture de la référence", "cout": None, "delai": None},
                        consequences={"favorable": "La référence est lue en entier et le rapprochement peut être examiné.", "defavorable": "Les fragments sont séparés et le rapprochement est retiré.", "inexploitable": "Les candidats restants sont conservés.", "reste_indetermine": "L'identité physique de l'objet."},
                        explication_ordinaire=e.explication_ordinaire, decharge=None if s1["origines_distinctes"] > 1 else "Les fragments viennent d'une seule origine : ils ne se confirment pas.",
                        affaiblirait="Un caractère illisible relu autrement, ou une référence manquant au registre.", motif=f"{len(ret)} candidat(s) commun(s)", parametres={"volume": s3["volume"], "criteres_ajoutes": s2["criteres_ajoutes"]})
    return Sortie({"piste": p["code"], "candidats": ret, "fusion": "aucune entité fusionnée"})


@vues("X03")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": f"Fragments, {s1['origines_distinctes']} origine(s)", "colonnes": ["Fragment", "Lecture", "Variantes", "Cliché", "Passage"], "lignes": [[f["id"], f["lecture"], ", ".join(f["variantes"]), f["cliche"], {"ref": f["citation"]["ref"]}] for f in s1["fragments"]]})
    if s3 := art.sortie(3):
        ec = {x["code"]: x["motifs"] for x in s3["ecartes"]}
        cit = {c["code"]: c["citation"] for c in art.sortie(2)["candidats"]}
        res.append({"type": "tableau", "titre": f"Candidats, {s3['volume']} examinés", "colonnes": ["Référence", "Situation", "Raison", "Registre"],
                    "lignes": [[c, {"etat": "ecarte", "texte": "écarté"} if c in ec else {"etat": "a_revoir", "texte": "compatible, à contrôler"}, "; ".join(f"{m['fragment']} : {', '.join(m['raisons'])}" for m in ec.get(c, [])), {"ref": r}] for c, r in cit.items()]})
    return res
