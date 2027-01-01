"""M03 • Refaire l'historique de l'enquête : ce qui a été demandé, fait, documenté, et ce qu'on pouvait savoir à une date."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile, avant, bornes, connu_a

C = {"widget": "citation"}
Id = Field(pattern=r"^[a-z0-9_]{2,30}$", title="Identifiant court")


class Demarche(Entree):
    id: str = Id
    genre: Literal["signalement", "recherche", "entretien", "saisie", "analyse", "revision", "decision"] = Field(title="Genre")
    libelle: str = Field(min_length=3, title="Démarche")
    demandee_le: DateCivile | None = Field(None, title="Demandée le")
    faite_le: DateCivile | None = Field(None, title="Faite le", description="Date de l'acte")
    consignee_le: DateCivile | None = Field(None, title="Compte rendu du", description="Distincte de la date de l'acte")
    citation: str | None = Field(None, title="Passage qui la documente", json_schema_extra=C)


class Suite(Entree):
    demarches: list[Demarche] = Field(min_length=1, title="Démarches")


def _etat(d: dict) -> str:
    return "documentee" if d["consignee_le"] and d["citation"] else "executee" if d["faite_le"] else "demandee" if d["demandee_le"] else "inconnue"


@operation("M03.1", Suite)
def suite(op: Op, e: Suite) -> Sortie:
    if len({d.id for d in e.demarches}) != len(e.demarches):
        raise Invalide("Deux démarches portent le même identifiant.")
    res, alertes = [], []
    for x in e.demarches:
        d = x.model_dump()
        for a, b, t in (("demandee_le", "faite_le", "faite avant d'être demandée"), ("faite_le", "consignee_le", "consignée avant d'être faite"), ("demandee_le", "consignee_le", "consignée avant d'être demandée")):
            if d[a] and d[b] and avant(d[b], d[a]):
                raise Invalide(f"« {x.libelle} » serait {t}. Vérifiez les dates.")
        if (x.faite_le or x.consignee_le) and not x.citation:
            alertes.append(f"« {x.libelle} » : aucune pièce ne documente cette exécution.")
        if x.citation:
            d["citation"] = op.citer(x.citation)["ref"]
        res.append({**d, "etat": _etat(d)})
    res.sort(key=lambda d: bornes(d["faite_le"] or d["demandee_le"] or d["consignee_le"])[0].isoformat() if d["faite_le"] or d["demandee_le"] or d["consignee_le"] else "9999")
    return Sortie({"demarches": res}, alertes=alertes, titre="Historique de l'enquête")


class Piste(Entree):
    id: str = Id
    libelle: str = Field(min_length=3, title="Piste")
    ouverture: str = Field(min_length=3, title="Motif d'ouverture")
    travail: list[str] = Field(default=[], title="Démarches effectivement faites", description="Identifiants de M03.1")
    reponse: str | None = Field(None, title="Réponse obtenue")
    abandon: str | None = Field(None, title="Motif exact d'abandon")
    abandon_le: DateCivile | None = Field(None, title="Abandonnée le")
    citation_abandon: str | None = Field(None, title="Passage qui le dit", json_schema_extra=C)
    hypothese: str | None = Field(None, title="Hypothèse liée", json_schema_extra={"widget": "ref:H"})


class Pistes(Entree):
    pistes: list[Piste] = Field(min_length=1, title="Pistes passées")


@operation("M03.2", Pistes)
def pistes(op: Op, e: Pistes) -> Sortie:
    ds = {d["id"]: d for d in op.section(1)["demarches"]}
    if len({p.id for p in e.pistes}) != len(e.pistes):
        raise Invalide("Deux pistes portent le même identifiant.")
    res, alertes = [], []
    for p in e.pistes:
        if inc := [t for t in p.travail if t not in ds]:
            raise Invalide(f"Démarche inconnue : {inc[0]}.")
        if p.reponse and not any(ds[t]["etat"] == "documentee" for t in p.travail):
            raise Invalide(f"« {p.libelle} » : une réponse exige au moins une démarche documentée.")
        if p.hypothese:
            op.objet(p.hypothese, "H")
        d = {**p.model_dump(), "non_faits": [t for t in p.travail if ds[t]["etat"] == "demandee"]}
        if p.abandon and not p.citation_abandon:
            alertes.append(f"« {p.libelle} » : le motif d'abandon n'est rattaché à aucune pièce.")
        if p.citation_abandon:
            d["citation_abandon"] = op.citer(p.citation_abandon)["ref"]
        res.append(d)
    return Sortie({"pistes": res}, alertes=alertes)


Statut = Literal["verifiee_sans_resultat", "ecartee_sur_hypothese", "en_attente", "non_retrouvee", "jamais_effectuee"]


class Classement(Entree):
    piste: str = Field(title="Piste")
    statut: Statut = Field(title="Statut")
    hypothese_d_exclusion: str | None = Field(None, title="Hypothèse qui a fondé la mise à l'écart")
    preuve_d_absence: str | None = Field(None, title="Passage établissant que rien n'a été fait", json_schema_extra=C)


class Classements(Entree):
    classements: list[Classement] = Field(min_length=1, title="Statut de chaque piste")


@operation("M03.3", Classements)
def classements(op: Op, e: Classements) -> Sortie:
    ps = {p["id"]: p for p in op.section(2)["pistes"]}
    ds = {d["id"]: d for d in op.section(1)["demarches"]}
    res = {}
    for c in e.classements:
        if c.piste not in ps:
            raise Invalide(f"Piste inconnue : {c.piste}.")
        etats = {ds[t]["etat"] for t in ps[c.piste]["travail"]}
        if c.statut == "verifiee_sans_resultat" and "documentee" not in etats:
            raise Invalide("« Vérifiée sans résultat » exige une démarche documentée.")
        if c.statut == "ecartee_sur_hypothese" and not c.hypothese_d_exclusion:
            raise Invalide("Précisez l'hypothèse qui a fondé la mise à l'écart.")
        if c.statut == "jamais_effectuee":
            if not c.preuve_d_absence:
                raise Invalide("« Jamais effectuée » doit être démontré. Sinon : « non retrouvée dans le corpus ».")
            if etats & {"executee", "documentee"}:
                raise Invalide("Une démarche de cette piste a pourtant été exécutée.")
            op.citer(c.preuve_d_absence)
        if c.statut == "non_retrouvee":
            op.lister("A")
        res[c.piste] = c.model_dump()
    man = [p for p in ps if p not in res]
    return Sortie({"classements": list(res.values())}, "partielle" if man else "realisee", f"Pistes sans statut : {', '.join(man)}" if man else "")


class Information(Entree):
    libelle: str = Field(min_length=3, title="Information")
    connue_le: DateCivile | None = Field(None, title="Connue de l'équipe le")
    publique_le: DateCivile | None = Field(None, title="Publique le")
    corrigee_le: DateCivile | None = Field(None, title="Corrigée le")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Vue(Entree):
    date: DateCivile = Field(title="Se placer à la date du", description="2006, 2006-05 ou 2006-05-12")
    informations: list[Information] = Field(default=[], title="Informations à situer")


@operation("M03.4", Vue)
def vue(op: Op, e: Vue) -> Sortie:
    """Rejoue l'état documentaire : ce qui est postérieur existe toujours au dossier, mais hors de cette vue."""
    lignes, apres = [], []
    for d in op.section(1)["demarches"]:
        dem, fait, cons = (connu_a(d[k], e.date) for k in ("demandee_le", "faite_le", "consignee_le"))
        if cons:
            etat = "résultat disponible"
        elif fait:
            etat = "faite, compte rendu encore indisponible" if cons is False else "faite, compte rendu non daté"
        elif dem:
            etat = "demandée, résultat encore indisponible"
        elif None in [x for x, k in ((dem, "demandee_le"), (fait, "faite_le"), (cons, "consignee_le")) if d[k]]:
            etat = "indéterminé à cette précision"
        else:
            apres.append({"id": d["id"], "libelle": d["libelle"]})
            continue
        lignes.append({"id": d["id"], "libelle": d["libelle"], "etat": etat, "citation": d["citation"] if cons else None, "ulterieur": cons is False})
    infos = []
    for i in e.informations:
        infos.append({**i.model_dump(), "citation": op.citer(i.citation)["ref"], "connue": connu_a(i.connue_le, e.date), "publique": connu_a(i.publique_le, e.date),
                      "correction_ulterieure": connu_a(i.corrigee_le, e.date) is False if i.corrigee_le else False})
    return Sortie({"date": e.date, "etat_documentaire": lignes, "posterieurs": apres, "informations": infos})


class Moyen(Entree):
    piste: str = Field(title="Piste")
    alors: str = Field(min_length=3, title="Moyens et pièces d'alors")
    aujourd_hui: str = Field(min_length=3, title="Moyens et pièces d'aujourd'hui")
    pieces_nouvelles: list[str] = Field(default=[], title="Pièces arrivées depuis l'abandon", json_schema_extra={"widget": "source"})
    condition: str = Field(min_length=5, title="Condition concrète qui rendrait un nouvel examen utile")


class Moyens(Entree):
    comparaisons: list[Moyen] = Field(min_length=1, title="Alors et aujourd'hui")


@operation("M03.5", Moyens)
def moyens(op: Op, e: Moyens) -> Sortie:
    ps = {p["id"]: p for p in op.section(2)["pistes"]}
    st = {c["piste"]: c for c in (op.art.sortie(3) or {}).get("classements", [])}
    res = []
    for m in e.comparaisons:
        if m.piste not in ps:
            raise Invalide(f"Piste inconnue : {m.piste}.")
        if m.alors.casefold() == m.aujourd_hui.casefold() and not m.pieces_nouvelles:
            raise EnAttente(f"« {ps[m.piste]['libelle']} » : rien n'a changé depuis, un nouvel examen n'est pas motivé.")
        for s in m.pieces_nouvelles:
            op.source(s)
        p = ps[m.piste]
        touche = bool(m.pieces_nouvelles) and bool(p["abandon"])
        res.append({**m.model_dump(), "abandon_initial": p["abandon"], "hypothese_d_exclusion": st.get(m.piste, {}).get("hypothese_d_exclusion"),
                    "reexamen_propose": touche, "statut": "à approuver par le responsable" if touche else "aucun réexamen proposé"})
    return Sortie({"comparaisons": res}, alertes=[f"« {ps[r['piste']]['libelle']} » : le motif d'abandon est à relire avec {', '.join(r['pieces_nouvelles'])}." for r in res if r["reexamen_propose"]])


@vues("M03")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        ref = min((bornes(d[k])[0] for d in s1["demarches"] for k in ("demandee_le", "faite_le", "consignee_le") if d[k]), default=None)
        if ref:
            el = lambda d, k: {"libelle": d["libelle"], "min": int((bornes(d[k])[0] - ref).total_seconds()), "max": int((bornes(d[k])[1] - ref).total_seconds()), **({"ref": d["citation"]} if d["citation"] else {})}  # noqa: E731
            res.append({"type": "frise", "titre": "Démarches", "origine": ref.isoformat(), "unite": "s",
                        "pistes": [{"nom": n, "elements": [el(d, k) for d in s1["demarches"] if d[k]]} for n, k in (("Demandées", "demandee_le"), ("Faites", "faite_le"), ("Consignées", "consignee_le"))]})
    if s2 := art.sortie(2):
        st = {c["piste"]: c["statut"].replace("_", " ") for c in (art.sortie(3) or {}).get("classements", [])}
        res.append({"type": "tableau", "titre": "Pistes", "colonnes": ["Piste", "Ouverte parce que", "Réponse", "Abandon", "Statut"],
                    "lignes": [[p["libelle"], p["ouverture"], p["reponse"], p["abandon"], st.get(p["id"])] for p in s2["pistes"]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": f"Ce que l'on savait : {s4['date']}", "colonnes": ["Démarche", "État à cette date", "Pièce"],
                    "lignes": [[x["libelle"], x["etat"], {"ref": x["citation"]} if x["citation"] else None] for x in s4["etat_documentaire"]]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Réexamens à approuver", "colonnes": ["Piste", "Alors", "Aujourd'hui", "Condition", "Statut"],
                    "lignes": [[c["piste"], c["alors"], c["aujourd_hui"], c["condition"], c["statut"]] for c in s5["comparaisons"]]})
    return res
