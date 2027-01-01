"""M44 • Contrôler biais et rapprochements entre affaires. La comparaison porte sur les seuls extraits prêtés par chaque responsable ; elle ne crée aucun lien."""
from __future__ import annotations

from itertools import combinations
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.agents import comparaison, contexte
from backend.analysis import textes
from backend.domain import droits
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot
from backend.storage.models import Source

C = {"widget": "citation"}
SUITE_SUSPECTE = 5   # mots identiques d'affilée dans deux dossiers : reprise à envisager


# --- M44.1 -----------------------------------------------------------------------------------------

class Choix(Entree):
    source: str = Field(title="Pièce choisie", json_schema_extra={"widget": "source"})
    motif: str = Field(min_length=3, title="Ce qui a guidé ce choix")


class Negligee(Entree):
    libelle: str = Field(min_length=3, title="Branche négligée")
    hypothese: str | None = Field(None, title="Hypothèse", json_schema_extra={"widget": "ref:H"})


class Audit(Entree):
    choix: list[Choix] = Field(min_length=1, title="Pièces choisies")
    cadrage: list[str] = Field(min_length=1, title="Questions posées au départ")
    premier_recit: str = Field(title="Premier récit", description="Passage qui a donné la première version", json_schema_extra=C)
    negligees: list[Negligee] = Field(default=[], title="Branches négligées repérées")


@operation("M44.1", Audit)
def audit(op: Op, e: Audit) -> Sortie:
    recit = op.citer(e.premier_recit)["ref"]
    choisies = {c.source: op.source(c.source) for c in e.choix}
    toutes = list(op.ctx.db.scalars(select(Source).where(Source.id.in_(depot.sources_visibles(op.ctx))).order_by(Source.code)))
    for s in toutes:
        op.dependre(s.code, "perimetre")
    ecartees = [s.code for s in toutes if s.code not in choisies]
    par = {}
    for s in choisies.values():
        par[s.producteur or "producteur non renseigné"] = par.get(s.producteur or "producteur non renseigné", 0) + 1
    citees = {n.hypothese for n in e.negligees if n.hypothese}
    for h in citees:
        op.objet(h, "H")
    muettes = []
    for v in op.lister("H"):
        pieces = {d["source"] for d in depot.dependances(op.ctx, v.code) if "source" in d}
        if v.code not in citees and not pieces & set(choisies):
            muettes.append(v.code)
    motifs = ([f"Hypothèses sans aucune pièce choisie : {', '.join(muettes)}."] if muettes else []) + (["Aucune branche négligée recherchée."] if not e.negligees else [])
    alertes = [f"{n} des {len(choisies)} pièces choisies viennent de « {p} »." for p, n in par.items() if n > 1 and n * 2 > len(choisies)]
    return Sortie({"choisies": [c.model_dump() for c in e.choix], "non_choisies": ecartees, "compte": {"choisies": len(choisies), "accessibles": len(toutes)}, "producteurs": par, "cadrage": e.cadrage,
                   "premier_recit": recit, "negligees": [n.model_dump() for n in e.negligees], "hypotheses_sans_piece": muettes},
                  "partielle" if motifs else "realisee", " ".join(motifs), alertes, titre="Biais de sélection et rapprochements")


# --- M44.2 -----------------------------------------------------------------------------------------

class CritereC(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{2,40}$", title="Identifiant court")
    libelle: str = Field(min_length=3, title="Fait comparé, décrit de manière homogène")


class Poser(Entree):
    affaires: list[str] = Field(min_length=1, title="Dossiers comparés", description="Codes de dossier, par exemple DOS-0002")
    criteres: list[CritereC] = Field(min_length=1, title="Critères fixés avant la comparaison")
    periode: str = Field(min_length=3, title="Période")
    corpus: str = Field(min_length=3, title="Corpus de référence")
    denominateur: int | None = Field(None, ge=1, title="Nombre de cas du corpus", description="Vide s'il est inconnu")
    selection: str = Field(min_length=5, title="Comment ces affaires ont été choisies")


@operation("M44.2", Poser)
def poser(op: Op, e: Poser) -> Sortie:
    ids = [c.id for c in e.criteres]
    if len(set(ids)) != len(ids):
        raise Invalide("Deux critères portent le même identifiant.")
    avant = op.art.sortie(2)
    nouveau = {"affaires": list(dict.fromkeys(x.strip().upper() for x in e.affaires)), **e.model_dump(exclude={"affaires"}), "denominateur_connu": e.denominateur is not None}
    if op.art.sortie(3) and avant != nouveau:
        raise Invalide("La comparaison a commencé : les critères ne changent plus. Ouvrez une nouvelle fiche pour d'autres critères.")
    return Sortie(nouveau, alertes=[] if e.denominateur else ["Nombre de cas inconnu : aucune ressemblance ne pourra être dite rare."])


# --- M44.3 -----------------------------------------------------------------------------------------

class ExtraitC(Entree):
    cle: str = Field(pattern=r"^[a-z0-9_]{1,20}$", title="Nom court")
    dossier: str = Field(title="Dossier")
    autorisation: str = Field(title="Autorisation", description="Code donné par le responsable de ce dossier, par exemple AUT01")
    ref: str = Field(title="Passage prêté")


class Constat(Entree):
    critere: str = Field(title="Critère")
    a: str = Field(title="Premier extrait")
    b: str = Field(title="Second extrait")
    verdict: Literal["semblable", "different", "non_comparable"] = Field(title="Constat")
    description: str = Field(min_length=3, title="Fait décrit dans les deux cas")
    frequence: Literal["frequent", "rare_documente", "rarete_inconnue"] = Field("rarete_inconnue", title="Fréquence de ce trait")
    appui_frequence: str | None = Field(None, title="Ce qui établit la rareté", description="Passage de ce dossier", json_schema_extra=C)
    expression: str | None = Field(None, title="Expression commune", description="Mots exacts partagés, s'il s'agit d'une formule")


class Rapprocher(Entree):
    extraits: list[ExtraitC] = Field(min_length=2, max_length=50, title="Extraits prêtés")
    constats: list[Constat] = Field(min_length=1, title="Constats, critère par critère")


def _textes(op: Op, extraits: list[dict]) -> dict[str, comparaison.Extrait]:
    """Relit chaque extrait sous son autorisation du moment. Un dossier qui n'a rien prêté répond comme s'il n'existait pas."""
    return {x["cle"]: comparaison.lire(op.ctx, x["dossier"], x["autorisation"], x["ref"]) for x in extraits}


def _suite_commune(a: str, b: str) -> str:
    """Plus longue suite de mots identiques, casse et accents mis à part."""
    regles = ("minuscules", "accents", "ligatures")
    xs, ys = textes.decouper(a, regles), textes.decouper(b, regles)
    meilleur, prec = (0, 0), [0] * (len(ys) + 1)
    for i, x in enumerate(xs, 1):
        cour = [0] * (len(ys) + 1)
        for j, y in enumerate(ys, 1):
            if x["mot"] == y["mot"]:
                cour[j] = prec[j - 1] + 1
                if cour[j] > meilleur[0]:
                    meilleur = (cour[j], i)
        prec = cour
    n, fin = meilleur
    return a[xs[fin - n]["debut"]:xs[fin - 1]["fin"]] if n else ""


@operation("M44.3", Rapprocher)
def rapprocher(op: Op, e: Rapprocher) -> Sortie:
    s2, ici = op.section(2), op.ctx.case.code
    permis = {ici, *s2["affaires"]}
    brut = [x.model_dump() | {"dossier": x.dossier.strip().upper()} for x in e.extraits]
    if len({x["cle"] for x in brut}) != len(brut):
        raise Invalide("Deux extraits portent le même nom court.")
    if hors := sorted({x["dossier"] for x in brut} - permis):
        raise Invalide(f"{hors[0]} ne fait pas partie des affaires retenues avant la comparaison.")
    if len({x["dossier"] for x in brut}) < 2:
        raise Invalide("Une comparaison entre affaires demande des extraits d'au moins deux dossiers.")
    lus = _textes(op, brut)
    for x in brut:
        if x["dossier"] == ici:
            op.objet(x["autorisation"])
            op.citer(x["ref"])
    criteres, res, alertes = {c["id"] for c in s2["criteres"]}, [], []
    for c in e.constats:
        if c.critere not in criteres:
            raise Invalide(f"« {c.critere} » n'a pas été fixé avant la comparaison.")
        if c.a not in lus or c.b not in lus or lus[c.a].dossier == lus[c.b].dossier:
            raise Invalide("Un constat compare deux extraits de dossiers différents.")
        if c.frequence == "rare_documente" and not (c.appui_frequence and s2["denominateur_connu"]):
            raise Invalide("Dire un détail rare exige le nombre de cas du corpus et le passage qui l'établit. Sinon, la rareté est inconnue.")
        d = c.model_dump() | {"appui_frequence": op.citer(c.appui_frequence)["ref"] if c.appui_frequence else None, "comptage": None}
        if c.expression:
            corpus = [{"code": x["cle"], "texte": lus[x["cle"]].texte} for x in brut]
            r = textes.rechercher(corpus, c.expression, ("minuscules", "accents", "ligatures"), contexte=0)
            par = {x["code"]: x["normalise"]["occurrences"] for x in r["par_texte"]}
            if c.verdict == "semblable" and not (par[c.a] and par[c.b]):
                raise Invalide(f"« {c.expression} » ne figure pas dans les deux extraits comparés.")
            d["comptage"] = {"par_extrait": par, "occurrences": r["normalise"]["occurrences"], "fenetres": r["normalise"]["fenetres"], "extraits_cherches": len(brut)}
            op.calcul("comptage_compare", textes.VERSION, {"expression": c.expression, "extraits": {x["cle"]: contexte.empreinte(lus[x["cle"]].texte) for x in brut}}, d["comptage"])
        res.append(d)
    faits = {(c["critere"], frozenset((c["a"], c["b"]))) for c in res}
    if len(faits) != len(res):
        raise Invalide("Le même critère est jugé deux fois pour les mêmes extraits.")
    paires = [(a["cle"], b["cle"]) for a, b in combinations(brut, 2) if a["dossier"] != b["dossier"]]
    manquent = [f"{k} ({a}, {b})" for k in sorted(criteres) for a, b in paires if (k, frozenset((a, b))) not in faits]
    if all(c["verdict"] == "semblable" for c in res):
        alertes.append("Seules des ressemblances sont relevées. Cherchez aussi ce qui sépare ces affaires.")
    for a, b in paires:
        suite = _suite_commune(lus[a].texte, lus[b].texte)
        if len(textes.decouper(suite)) >= SUITE_SUSPECTE:
            alertes.append(f"{a} et {b} partagent mot pour mot « {suite} » : reprise d'une même source à vérifier.")
    bilan = {v: sum(c["verdict"] == v for c in res) for v in ("semblable", "different", "non_comparable")}
    return Sortie({"extraits": [x | {"empreinte": contexte.empreinte(lus[x["cle"]].texte)} for x in brut], "constats": res, "bilan": bilan, "comparaisons_prevues": len(criteres) * len(paires),
                   "comparaisons_faites": len(res), "denominateur": s2["denominateur"], "identites": "aucune fusion, aucun code commun entre dossiers"},
                  "partielle" if manquent else "realisee", f"Comparaisons non faites : {' ; '.join(manquent[:10])}." if manquent else "", alertes)


# --- M44.4 -----------------------------------------------------------------------------------------

class Origine(Entree):
    extrait: str = Field(title="Extrait d'origine", description="Nom court de l'extrait qui a diffusé la formule, par exemple une dépêche")
    expression: str = Field(min_length=3, title="Mots repris")
    reprises: list[str] = Field(min_length=1, title="Extraits qui la reprennent")


class Circuler(Entree):
    origines: list[Origine] = Field(default=[], title="Origines communes trouvées")
    incompatibilites: list[str] = Field(default=[], title="Incompatibilités de calendrier")
    contre_exemples: list[str] = Field(default=[], title="Contre-exemples", description="Affaires ou faits qui portent le même trait sans lien")
    confusions: list[str] = Field(default=[], title="Confusions de sources possibles")
    rapprochements_tentes: int = Field(ge=1, title="Rapprochements tentés", description="Y compris ceux qui n'ont rien donné")


@operation("M44.4", Circuler)
def circuler(op: Op, e: Circuler) -> Sortie:
    s3 = op.section(3)
    lus = _textes(op, s3["extraits"])
    if e.rapprochements_tentes < s3["comparaisons_faites"]:
        raise Invalide(f"{s3['comparaisons_faites']} comparaisons figurent déjà dans la fiche : le nombre tenté ne peut pas être inférieur.")
    regles, dependants, origines = ("minuscules", "accents", "ligatures"), set(), []
    for o in e.origines:
        for cle in (o.extrait, *o.reprises):
            if cle not in lus:
                raise Invalide(f"Extrait inconnu : {cle}.")
            if not textes.compter(lus[cle].texte, o.expression, regles)["occurrences"]:
                raise Invalide(f"« {o.expression} » ne figure pas dans l'extrait {cle}.")
        portee = {o.extrait, *o.reprises}
        touches = []
        for i, c in enumerate(s3["constats"]):
            formule = c["expression"] and {c["a"], c["b"]} <= portee and (textes.compter(o.expression, c["expression"], regles)["occurrences"] or textes.compter(c["expression"], o.expression, regles)["occurrences"])
            if formule:
                dependants.add(i)
                touches.append(i)
        origines.append({**o.model_dump(), "constats_dependants": touches})
    constats = [{"rang": i, "critere": c["critere"], "verdict": c["verdict"], "statut": "dependant" if i in dependants else "sans_origine_commune_connue"} for i, c in enumerate(s3["constats"])]
    non_cherche = [n for n, v in (("contre-exemples", e.contre_exemples), ("calendrier", e.incompatibilites), ("origine commune", e.origines)) if not v]
    return Sortie({"origines": origines, "constats": constats, "incompatibilites": e.incompatibilites, "contre_exemples": e.contre_exemples, "confusions": e.confusions, "rapprochements_tentes": e.rapprochements_tentes,
                   "ressemblances_hors_reprise": sum(c["verdict"] == "semblable" and c["statut"] != "dependant" for c in constats), "sans_resultat": non_cherche},
                  alertes=[f"Rien relevé pour : {', '.join(non_cherche)}. Dites-le dans la conclusion si la recherche n'a pas été faite."] if non_cherche else [])


# --- M44.5 -----------------------------------------------------------------------------------------

class Conclure(Entree):
    hypothese_de_lien: str | None = Field(None, title="Hypothèse de lien", description="Vide : aucun lien proposé")
    verification: str | None = Field(None, title="Vérification indépendante", description="Passage de ce dossier, distinct des extraits comparés", json_schema_extra=C)
    test_specifique: str | None = Field(None, title="Test propre à cette hypothèse")
    valider: bool = Field(False, title="Valider le lien", description="Décision du responsable")


@operation("M44.5", Conclure, rejouable=False)
def conclure(op: Op, e: Conclure) -> Sortie:
    s3, s4 = op.section(3), op.section(4)
    base = {"hypothese_de_lien": e.hypothese_de_lien, "test_specifique": e.test_specifique, "verification": None, "proposes": [], "valides": [], "priorite": "aucune"}
    if not e.hypothese_de_lien:
        if e.valider:
            raise Invalide("Il n'y a aucun lien à valider.")
        return Sortie({**base, "statut": "comparaison_consignee_sans_lien"})
    if not s4["ressemblances_hors_reprise"]:
        raise Invalide("Toutes les ressemblances viennent d'une même origine ou il n'y en a aucune : elles ne fondent aucune hypothèse de lien.")
    if not e.verification:
        raise EnAttente("Une vérification indépendante est exigée avant toute hypothèse de lien entre affaires.")
    ref = op.citer(e.verification)["ref"]
    if ref.split("[")[0] in {x["ref"].split("[")[0] for x in s3["extraits"] if x["dossier"] == op.ctx.case.code}:
        raise Invalide("La vérification ne peut pas être l'extrait déjà comparé.")
    base["verification"] = ref
    if not e.test_specifique:
        if e.valider:
            raise Invalide("Un lien sans test propre ne se valide pas.")
        return Sortie({**base, "statut": "consignee_sans_priorite"}, alertes=["Aucun test propre à cette hypothèse : elle est consignée, sans priorité."])
    if e.valider:
        op.ctx.exiger(droits.DECIDER)
        return Sortie({**base, "statut": "lien_valide_par_le_responsable", "valides": [e.hypothese_de_lien], "priorite": "à décider en M45", "par": op.ctx.user.login},
                      alertes=["Cette validation ne vaut que dans ce dossier. Rien n'est écrit dans l'autre."])
    return Sortie({**base, "statut": "rapprochement_propose", "proposes": [e.hypothese_de_lien], "priorite": "à décider en M45"})


@vues("M44")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s := art.sortie(1):
        res.append({"type": "tableau", "titre": "Ce qui a guidé la sélection", "colonnes": ["Pièce", "Motif"], "lignes": [[{"ref": c["source"]}, c["motif"]] for c in s["choisies"]]})
        res.append({"type": "liste", "titre": "Pièces accessibles non choisies", "elements": [{"ref": c} for c in s["non_choisies"]]})
    if s := art.sortie(2):
        res.append({"type": "texte", "titre": "Cadre de comparaison", "paragraphes": [f"Affaires : {', '.join(s['affaires'])}. Période : {s['periode']}.", f"Corpus : {s['corpus']}. Nombre de cas : {s['denominateur'] or 'inconnu'}.",
                                                                                      f"Sélection : {s['selection']}"]})
    if s := art.sortie(3):
        statuts = {c["rang"]: c["statut"] for c in (art.sortie(4) or {}).get("constats", [])}
        lib = {x["cle"]: f"{x['dossier']}, {x['cle']}" for x in s["extraits"]}
        res.append({"type": "tableau", "titre": "Comparaison, sans lien entre dossiers", "colonnes": ["Critère", "Extraits", "Constat", "Fréquence", "Origine"],
                    "lignes": [[c["critere"], f"{lib[c['a']]} / {lib[c['b']]}", c["verdict"].replace("_", " "), c["frequence"].replace("_", " "),
                                {"etat": "dependant", "texte": "Reprise d'une même source"} if statuts.get(i) == "dependant" else "Aucune origine commune connue" if i in statuts else None] for i, c in enumerate(s["constats"])]})
    if s := art.sortie(5):
        res.append({"type": "texte", "titre": "Conclusion", "paragraphes": [s["statut"].replace("_", " ").capitalize() + ".", *(s["proposes"] or s["valides"])]})
    return res
