"""M35 • Confronter fibres, objets et marques : niveau de comparaison documenté, groupes de transfert, retrait d'une correspondance."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues

C = {"widget": "citation"}
NIVEAUX = ("ressemblance_visuelle", "compatibilite_de_classe", "comparaison_instrumentale", "attribution_formulee")
Niveau = Literal["ressemblance_visuelle", "compatibilite_de_classe", "comparaison_instrumentale", "attribution_formulee"]


class Trace(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant court")
    description: str = Field(min_length=3, title="Description exacte")
    collecte: str = Field(min_length=3, title="Point de collecte")
    compare_a: str | None = Field(None, title="Objet comparé")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Traces(Entree):
    traces: list[Trace] = Field(min_length=1, title="Traces relevées")


@operation("M35.1", Traces)
def traces(op: Op, e: Traces) -> Sortie:
    if len({t.id for t in e.traces}) != len(e.traces):
        raise Invalide("Deux traces portent le même identifiant.")
    return Sortie({"traces": [{**t.model_dump(), "citation": op.citer(t.citation)["ref"]} for t in e.traces]}, titre="Traces et matières")


class Comparaison(Entree):
    trace: str = Field(title="Trace")
    niveau: Niveau = Field(title="Niveau atteint")
    conclusion: str = Field(min_length=3, title="Conclusion signée, telle qu'écrite")
    citation: str | None = Field(None, title="Passage du rapport signé", json_schema_extra=C)
    correction: str | None = Field(None, title="Passage d'une correction ultérieure", json_schema_extra=C)


class Comparaisons(Entree):
    comparaisons: list[Comparaison] = Field(min_length=1, title="Comparaisons")


@operation("M35.2", Comparaisons)
def comparaisons(op: Op, e: Comparaisons) -> Sortie:
    ts = {t["id"]: t for t in op.section(1)["traces"]}
    res = []
    for c in e.comparaisons:
        if c.trace not in ts:
            raise Invalide(f"Trace inconnue : {c.trace}.")
        if c.niveau != "ressemblance_visuelle" and not c.citation:
            raise Invalide(f"{c.trace} : ce niveau exige le passage du rapport signé. Sans lui, il ne reste qu'une ressemblance visuelle.")
        if c.niveau in ("comparaison_instrumentale", "attribution_formulee") and not ts[c.trace]["compare_a"]:
            raise Invalide(f"{c.trace} : aucun objet comparé n'est indiqué.")
        res.append({**c.model_dump(), "citation": op.citer(c.citation, c.conclusion)["ref"] if c.citation else None, "correction": op.citer(c.correction) if c.correction else None,
                    "identification": c.niveau == "attribution_formulee" and not c.correction, "a_relire": bool(c.correction)})
    return Sortie({"comparaisons": res}, alertes=[f"{r['trace']} : ressemblance visuelle seule, aucune identification." for r in res if r["niveau"] == "ressemblance_visuelle"]
                  + [f"{r['trace']} : une correction ultérieure existe, conclusion à relire." for r in res if r["a_relire"]])


class Contact(Entree):
    traces: list[str] = Field(min_length=1, title="Traces concernées")
    moment: Literal["avant", "pendant", "apres", "collecte", "emballage", "transport", "inconnu"] = Field(title="Moment")
    description: str = Field(min_length=5, title="Contact ou changement d'état")
    citation: str | None = Field(None, title="Passage", json_schema_extra=C)


class Contacts(Entree):
    contacts: list[Contact] = Field(min_length=1, title="Contacts ordinaires et manipulations")


@operation("M35.3", Contacts)
def contacts(op: Op, e: Contacts) -> Sortie:
    ids = {t["id"] for t in op.section(1)["traces"]}
    res = []
    for c in e.contacts:
        if set(c.traces) - ids:
            raise Invalide("Un contact vise une trace inconnue.")
        if c.moment in ("collecte", "emballage", "transport") and not c.citation:
            raise Invalide("Une manipulation de collecte, d'emballage ou de transport doit être documentée.")
        res.append({**c.model_dump(), "citation": op.citer(c.citation)["ref"] if c.citation else None, "etat": "documenté" if c.citation else "supposé"})
    return Sortie({"contacts": res, "sans_contact": sorted(ids - {t for c in res for t in c["traces"]})})


class Groupe(Entree):
    traces: list[str] = Field(min_length=1, title="Traces")
    transfert_commun: str = Field(min_length=5, title="Transfert unique qui expliquerait leur présence")
    autres_sources: list[str] = Field(min_length=1, title="Autres sources possibles du matériau")
    temoin: Literal["teste", "non_teste", "inconnu"] = Field(title="Zone témoin")


class Groupes(Entree):
    groupes: list[Groupe] = Field(min_length=1, title="Groupes de transfert")


@operation("M35.4", Groupes, rejouable=False)
def groupes(op: Op, e: Groupes) -> Sortie:
    ts = {t["id"]: t for t in op.section(1)["traces"]}
    toutes = [t for g in e.groupes for t in g.traces]
    if set(toutes) - set(ts):
        raise Invalide("Un groupe vise une trace inconnue.")
    if len(set(toutes)) != len(toutes):
        raise Invalide("Une trace ne peut appartenir qu'à un groupe de transfert.")
    if man := sorted(set(ts) - set(toutes)):
        raise EnAttente(f"Traces sans groupe : {', '.join(man)}. Une trace isolée forme son propre groupe.")
    anciens = {tuple(sorted(g["traces"])): g["famille"] for g in (op.art.sortie(4) or {}).get("groupes", [])}
    res = []
    for g in e.groupes:
        cits = [ts[t]["citation"] for t in g.traces]
        k = tuple(sorted(g.traces))
        code = anciens.get(k) or op.creer("G", {"description": g.transfert_commun, "origine": cits[0], "membres": cits, "certitude": "possible", "justification": "M35 : un même transfert peut expliquer ces traces"}, titre=g.transfert_commun[:200], deps=cits).code
        res.append({**g.model_dump(), "famille": code})
    return Sortie({"groupes": res, "traces_inventoriees": len(ts), "observations_a_comparer": len(res)}, alertes=[f"{g['famille']} : zone témoin non testée." for g in res if g["temoin"] != "teste"])


class Dependance(Entree):
    conclusion: str = Field(min_length=5, title="Conclusion ou branche")
    hypothese: str | None = Field(None, title="Hypothèse", json_schema_extra={"widget": "ref:H"})
    appuis: list[str] = Field(min_length=1, title="Groupes sur lesquels elle repose", description="Codes G de M35.4")


class Retrait(Entree):
    retirer: str = Field(title="Groupe à retirer", description="La correspondance la plus médiatisée si son rapport manque")
    dependances: list[Dependance] = Field(min_length=1, title="Conclusions et leurs appuis")
    annexe_necessaire: str = Field(min_length=3, title="Annexe qui la rétablirait")


@operation("M35.5", Retrait)
def retrait(op: Op, e: Retrait) -> Sortie:
    gs = {g["famille"]: g for g in op.section(4)["groupes"]}
    comp = {c["trace"]: c for c in op.section(2)["comparaisons"]}
    if e.retirer not in gs:
        raise Invalide(f"Groupe inconnu : {e.retirer}.")
    res = []
    for d in e.dependances:
        if inc := [a for a in d.appuis if a not in gs]:
            raise Invalide(f"Groupe inconnu : {inc[0]}.")
        if d.hypothese:
            op.objet(d.hypothese, "H")
        reste = [a for a in dict.fromkeys(d.appuis) if a != e.retirer]
        res.append({**d.model_dump(), "reste": reste, "situation": "inchangée" if e.retirer not in d.appuis else "sans appui matériel" if not reste else "moins étayée"})
    sans_rapport = [t for t in gs[e.retirer]["traces"] if not comp.get(t, {}).get("citation")]
    return Sortie({"retirer": e.retirer, "rapport_manquant_pour": sans_rapport, "effets": res, "annexe_necessaire": e.annexe_necessaire})


@vues("M35")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        cmp_ = {c["trace"]: c for c in (art.sortie(2) or {}).get("comparaisons", [])}
        grp = {t: g["famille"] for g in (art.sortie(4) or {}).get("groupes", []) for t in g["traces"]}
        res.append({"type": "tableau", "titre": "Traces", "colonnes": ["Trace", "Collecte", "Niveau de comparaison", "Groupe", "Passage"],
                    "lignes": [[t["description"], t["collecte"], cmp_[t["id"]]["niveau"].replace("_", " ") if t["id"] in cmp_ else None, {"ref": grp[t["id"]]} if t["id"] in grp else None, {"ref": t["citation"]}] for t in s1["traces"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "Contacts et manipulations", "colonnes": ["Moment", "Description", "Traces", "État"], "lignes": [[c["moment"], c["description"], ", ".join(c["traces"]), c["etat"]] for c in s3["contacts"]]})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": f"Sans {s5['retirer']}", "colonnes": ["Conclusion", "Situation", "Reste"], "lignes": [[x["conclusion"], x["situation"], ", ".join(x["reste"]) or "rien"] for x in s5["effets"]]})
    return res
