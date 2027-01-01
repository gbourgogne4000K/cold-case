"""M26 • Examiner vidéos et enregistrements : supports, horodatages distincts, écoute à l'aveugle, alignement vérifié."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import synchro
from backend.analysis.exact import Exact, exact
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import calculer

C = {"widget": "citation"}


class Flux(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant du flux")
    source: str = Field(title="Pièce", json_schema_extra={"widget": "source"})
    piste: str = Field(min_length=1, title="Piste")
    duree: Exact | None = Field(None, title="Durée (s)")
    images_par_seconde: Exact | None = Field(None, title="Images par seconde", description="Vide si inconnu")
    copie_de: str | None = Field(None, title="Copie ou dérivé de")
    traitements: list[str] = Field(default=[], title="Traitements déclarés")
    natif: bool = Field(title="Support natif disponible")


class Supports(Entree):
    flux: list[Flux] = Field(min_length=1, title="Flux")


@operation("M26.1", Supports)
def supports(op: Op, e: Supports) -> Sortie:
    ids = {f.id for f in e.flux}
    if len(ids) != len(e.flux):
        raise Invalide("Deux flux portent le même identifiant.")
    res, alertes = [], []
    for f in e.flux:
        s = op.source(f.source)
        if f.copie_de and (f.copie_de not in ids or f.copie_de == f.id):
            raise Invalide(f"{f.id} : flux d'origine inconnu.")
        lue = s.meta.get("duree_s") or s.meta.get("duree")
        if f.duree is not None and lue is not None and abs(exact(f.duree) - exact(str(lue))) > 1:
            alertes.append(f"{f.id} : durée saisie différente de la durée lue dans le fichier ({lue} s).")
        if not f.natif:
            alertes.append(f"{f.id} : support natif non disponible, l'analyse porte sur une copie.")
        res.append(f.model_dump(mode="json"))
    return Sortie({"flux": res}, alertes=alertes, titre="Enregistrements")


def _flux(op: Op) -> dict[str, dict]:
    return {f["id"]: f for f in op.section(1)["flux"]}


class Marque(Entree):
    flux: str = Field(title="Flux")
    genre: Literal["incruste", "compteur_lecteur", "heure_fichier", "heure_reelle"] = Field(title="Type d'horodatage")
    valeur: str = Field(min_length=1, title="Valeur, telle qu'affichée")
    citation: str | None = Field(None, title="Passage ou contrôle", json_schema_extra=C)


class Discontinuite(Entree):
    flux: str = Field(title="Flux")
    genre: Literal["coupure", "absence", "acceleration", "ralenti"] = Field(title="Genre")
    debut: Exact = Field(title="Début (s)")
    fin: Exact = Field(title="Fin (s)")


class Continuite(Entree):
    horodatages: list[Marque] = Field(min_length=1, title="Horodatages")
    discontinuites: list[Discontinuite] = Field(default=[], title="Discontinuités")
    champ: dict[str, str] = Field(default={}, title="Étendue du champ", description="Par flux, ce que la caméra couvre")
    lecture_complete: bool = Field(title="Flux parcourus en entier")


@operation("M26.2", Continuite)
def continuite(op: Op, e: Continuite) -> Sortie:
    fs = _flux(op)
    for x in [*e.horodatages, *e.discontinuites]:
        if x.flux not in fs:
            raise Invalide(f"Flux inconnu : {x.flux}.")
    hs = []
    for h in e.horodatages:
        if h.genre == "heure_reelle" and not h.citation:
            raise Invalide(f"{h.flux} : une heure réelle exige le contrôle qui l'établit. Sinon, c'est une heure affichée.")
        hs.append({**h.model_dump(), "citation": op.citer(h.citation)["ref"] if h.citation else None})
    for d in e.discontinuites:
        du = fs[d.flux]["duree"]
        if exact(d.fin) < exact(d.debut) or exact(d.debut) < 0 or du is not None and exact(d.fin) > exact(du):
            raise Invalide(f"{d.flux} : discontinuité hors du flux ou inversée.")
    return Sortie({"horodatages": hs, "discontinuites": [d.model_dump(mode="json") for d in e.discontinuites], "champ": e.champ, "continuite": "vérifiée" if e.lecture_complete else "non vérifiée"},
                  "realisee" if e.lecture_complete else "partielle", "" if e.lecture_complete else "Continuité non vérifiée : les flux n'ont pas été parcourus en entier.")


class Transcription(Entree):
    flux: str = Field(title="Flux")
    debut: Exact = Field(title="Début (s)")
    fin: Exact = Field(title="Fin (s)")
    texte: str = Field(min_length=1, title="Ce que vous entendez ou voyez")
    incertain: list[str] = Field(default=[], title="Mots incertains")
    locuteur: str = Field(default="non identifié", title="Locuteur")
    transcription_vue_avant: bool = Field(title="Une transcription avait déjà été lue")
    transcription_existante: str | None = Field(None, title="Transcription existante à comparer", json_schema_extra=C)


class Transcriptions(Entree):
    passages: list[Transcription] = Field(min_length=1, title="Passages")


@operation("M26.3", Transcriptions)
def transcriptions(op: Op, e: Transcriptions) -> Sortie:
    fs, res = _flux(op), []
    for p in e.passages:
        if p.flux not in fs:
            raise Invalide(f"Flux inconnu : {p.flux}.")
        du = fs[p.flux]["duree"]
        if exact(p.fin) <= exact(p.debut) or du is not None and exact(p.fin) > exact(du):
            raise Invalide(f"{p.flux} : passage hors du flux ou vide.")
        if abs_ := [m for m in p.incertain if m.casefold() not in p.texte.casefold()]:
            raise Invalide(f"Mot incertain absent du texte : {abs_[0]}.")
        ex = op.citer(p.transcription_existante) if p.transcription_existante else None
        accord = None if ex is None else " ".join(ex["texte"].casefold().split()).strip("«». ") == " ".join(p.texte.casefold().split()).strip("«». ")
        res.append({**p.model_dump(mode="json"), "ecoute": "informée" if p.transcription_vue_avant else "sans suggestion", "existante": ex, "accord": accord})
    return Sortie({"passages": res}, alertes=[f"{r['flux']} à {r['debut']} s : deux lectures différentes, conservées." for r in res if r["accord"] is False]
                  + [f"{r['flux']} à {r['debut']} s : écoute informée par une transcription déjà lue." for r in res if r["transcription_vue_avant"]])


class Traitement(Entree):
    flux: str = Field(title="Flux d'origine")
    derive: str = Field(min_length=2, title="Extrait traité")
    outil: str = Field(min_length=2, title="Outil et version")
    reglages: dict[str, str] = Field(title="Réglages")
    genre: Literal["recadrage", "contraste", "stabilisation", "filtrage_audio", "ralenti", "reconstruction_generative"] = Field(title="Transformation")


class Traitements(Entree):
    traitements: list[Traitement] = Field(default=[], title="Extraits traités")
    aucun: bool = Field(default=False, title="Aucun extrait traité")


@operation("M26.4", Traitements)
def traitements(op: Op, e: Traitements) -> Sortie:
    fs, res = _flux(op), []
    if not e.traitements and not e.aucun:
        raise EnAttente("Décrivez les traitements, ou indiquez qu'aucun extrait n'a été traité.")
    for t in e.traitements:
        if t.flux not in fs:
            raise Invalide(f"Flux inconnu : {t.flux}.")
        if not t.reglages:
            raise Invalide(f"{t.derive} : notez les réglages pour que le traitement soit reproductible.")
        gen = t.genre == "reconstruction_generative"
        res.append({**t.model_dump(), "usage": "illustration synthétique, jamais une observation" if gen else "aide à la lecture, à comparer à l'original", "details_recevables": not gen})
    return Sortie({"traitements": res}, alertes=[f"{r['derive']} : reconstruction générative, ses détails sont écartés." for r in res if not r["details_recevables"]])


class Repere(Entree):
    nom: str = Field(min_length=1, title="Événement commun")
    a: Exact = Field(title="Temps dans A (s)")
    b: Exact = Field(title="Temps dans B (s)")
    marge: Exact = Field("0", title="Marge de lecture (s)")


class Aligner(Entree):
    flux_a: str = Field(title="Flux A")
    flux_b: str = Field(title="Flux B")
    reperes: list[Repere] = Field(min_length=1, title="Repères communs")
    tolerance: Exact = Field("0", title="Tolérance (s)")


@operation("M26.5", Aligner)
def aligner(op: Op, e: Aligner) -> Sortie:
    fs = _flux(op)
    if e.flux_a not in fs or e.flux_b not in fs or e.flux_a == e.flux_b:
        raise Invalide("Choisissez deux flux différents.")
    rs = [{"nom": r.nom, "a": r.a, "b": r.b, "marge_b": r.marge} for r in e.reperes]
    for r in e.reperes:
        for f, t in ((e.flux_a, r.a), (e.flux_b, r.b)):
            if fs[f]["duree"] is not None and exact(t) > exact(fs[f]["duree"]):
                raise Invalide(f"« {r.nom} » tombe après la fin de {f}.")
    x = calculer(synchro.aligner, rs, tolerance=e.tolerance)
    code = op.calcul("synchro", synchro.VERSION, {"reperes": rs, "tolerance": e.tolerance}, x, f"Alignement {e.flux_a} et {e.flux_b}")
    mot = {"non_verifiable": "Un seul repère fixe le décalage sans rien vérifier : il en faut un autre.",
           "desaccord": "Les repères ne s'accordent pas sur un décalage constant : " + ", ".join(f"{r['nom']} résidu {r['residu']} s" for r in x["residus"] if not r["accord"]),
           "ordre_inverse": "Deux repères n'ont pas le même ordre dans les deux flux."}.get(x["statut"], "")
    return Sortie({"calcul": code, "flux": [e.flux_a, e.flux_b], "aligne": x["statut"] == "aligne", **x}, "partielle" if mot else "realisee", mot)


@vues("M26")
def _vues(art: Artefact) -> list[dict]:
    res = []
    n = lambda x: None if x is None else float(exact(x))  # noqa: E731 - affichage seulement
    if s1 := art.sortie(1):
        s2, s5 = art.sortie(2) or {"discontinuites": []}, art.sortie(5)
        res.append({"type": "frise", "titre": "Flux", "origine": None, "unite": "s", "pistes": [{"nom": f"{f['id']}, {f['piste']}", "elements": [
            {"libelle": "enregistrement", "min": 0, "max": n(f["duree"]), "ref": f["source"]}, *({"libelle": d["genre"], "min": n(d["debut"]), "max": n(d["fin"]), "etat": "absence"} for d in s2["discontinuites"] if d["flux"] == f["id"]),
            *({"libelle": r["nom"], "min": n(r["ab"[i]]), "max": n(r["ab"[i]]), "etat": "accord" if r["accord"] else "ecart"} for i, fid in enumerate(s5["flux"] if s5 else []) if fid == f["id"] for r in s5["residus"])]} for f in s1["flux"]]})
        if s5:
            res.append({"type": "tableau", "titre": f"Alignement, décalage {s5['decalage']} s", "colonnes": ["Repère", "A (s)", "B (s)", "Résidu (s)", "Accord"], "lignes": [[r["nom"], r["a"], r["b"], r["residu"], "oui" if r["accord"] else {"etat": "ecart", "texte": "non"}] for r in s5["residus"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "Lectures", "colonnes": ["Flux", "Début (s)", "Texte", "Écoute", "Lecture existante"], "lignes": [[p["flux"], p["debut"], p["texte"], p["ecoute"], {"ref": p["existante"]["ref"]} if p["existante"] else None] for p in s3["passages"]]})
    if (s4 := art.sortie(4)) and s4["traitements"]:
        res.append({"type": "tableau", "titre": "Traitements", "colonnes": ["Extrait", "Transformation", "Outil", "Usage"], "lignes": [[t["derive"], t["genre"].replace("_", " "), t["outil"], t["usage"]] for t in s4["traitements"]]})
    return res
