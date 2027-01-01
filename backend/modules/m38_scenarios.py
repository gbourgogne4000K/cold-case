"""M38 • Rejouer chaque scénario de bout en bout : mêmes contrôles pour les deux branches, première divergence observable."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis import contraintes
from backend.analysis.exact import Exact, exact, rendre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import Duree

Statut = Literal["documentee", "deduite", "supposee", "inconnue"]


class EtatInitial(Entree):
    lieu: str | None = Field(None, title="Lieu de départ de l'acteur")
    possede: list[str] = Field(default=[], title="Objets ou accès disponibles")
    sait: list[str] = Field(default=[], title="Informations déjà connues")


class Etape(Entree):
    action: str = Field(min_length=3, title="Action")
    acteur: str = Field(min_length=1, title="Acteur fonctionnel", description="Un rôle, pas un nom")
    de: str | None = Field(None, title="Depuis")
    vers: str | None = Field(None, title="Vers")
    duree_min: Duree | None = Field(None, title="Durée minimale", description="Vide si inconnue")
    duree_max: Duree | None = Field(None, title="Durée maximale")
    disponible: Duree | None = Field(None, title="Temps disponible", description="Écart entre les deux repères documentés")
    requiert: list[str] = Field(default=[], title="Objets, accès ou informations nécessaires")
    donne: list[str] = Field(default=[], title="Objets, accès ou informations obtenus")
    observable: str | None = Field(None, title="Ce qu'on pourrait observer")


class Scenario(Entree):
    hypothese: str = Field(title="Hypothèse", json_schema_extra={"widget": "ref:H"})
    etapes: list[Etape] = Field(min_length=1, title="Étapes")


class Decrire(Entree):
    initial: EtatInitial = Field(title="État initial commun")
    scenarios: list[Scenario] = Field(min_length=2, max_length=2, title="Deux scénarios")


@operation("M38.1", Decrire)
def decrire(op: Op, e: Decrire) -> Sortie:
    hs = [op.objet(s.hypothese, "H") for s in e.scenarios]
    if hs[0].code == hs[1].code:
        raise Invalide("Il faut deux hypothèses différentes.")
    for s in e.scenarios:
        for i, x in enumerate(s.etapes, 1):
            if x.duree_min is not None and x.duree_max is not None and exact(x.duree_max) < exact(x.duree_min):
                raise Invalide(f"{s.hypothese}, étape {i} : durées inversées.")
    return Sortie(e.model_dump(mode="json"), titre=f"{hs[0].code} et {hs[1].code}, pas à pas")


def _sc(op: Op) -> dict[str, list[dict]]:
    return {s["hypothese"]: s["etapes"] for s in op.section(1)["scenarios"]}


class Marque(Entree):
    hypothese: str = Field(title="Hypothèse", json_schema_extra={"objets": ["H"]})
    etape: int = Field(ge=1, title="Étape n°")
    statut: Statut = Field(title="Statut")
    appuis: list[str] = Field(default=[], title="Assertions et événements", json_schema_extra={"widget": "ref:A", "objets": ["E", "CALC"]})


class Marquer(Entree):
    marques: list[Marque] = Field(min_length=1, title="Statut de chaque transition")


@operation("M38.2", Marquer)
def marquer(op: Op, e: Marquer) -> Sortie:
    sc, res, reserves = _sc(op), {}, []
    for m in e.marques:
        if m.hypothese not in sc or m.etape > len(sc[m.hypothese]):
            raise Invalide(f"Étape inconnue : {m.hypothese}, {m.etape}.")
        vs = [op.objet(a, ("A", "E", "CALC")) for a in m.appuis]
        cats = [v.objet.categorie for v in vs]
        reserves += [f"{m.hypothese}, étape {m.etape} : {v.code} porte une réserve, à garder avec la déduction : {r}" for v in vs if v.objet.categorie == "CALC" for r in v.donnees.get("reserves") or []]
        if m.statut == "documentee" and not set(cats) & {"A", "E"}:
            raise Invalide(f"{m.hypothese}, étape {m.etape} : une transition documentée cite une assertion ou un événement.")
        if m.statut == "deduite" and not cats:
            raise Invalide(f"{m.hypothese}, étape {m.etape} : une déduction indique de quoi elle part.")
        if (m.hypothese, m.etape) in res:
            raise Invalide("Une étape est marquée deux fois.")
        res[m.hypothese, m.etape] = m.model_dump()
    man = [f"{h} étape {i}" for h, es in sc.items() for i in range(1, len(es) + 1) if (h, i) not in res]
    return Sortie({"marques": list(res.values())}, "partielle" if man else "realisee", f"Transitions sans statut : {', '.join(man)}" if man else "", alertes=reserves)


class Continuite(Entree):
    pass


def rejouer_pas(initial: dict, etapes: list[dict]) -> list[dict]:
    """Suit positions, ressources et durées. Une donnée absente rend l'étape indéterminée, jamais possible par défaut."""
    lieux: dict[str, str | None] = {}
    dispo, res = {x.casefold() for x in [*initial["possede"], *initial["sait"]]}, []
    for i, x in enumerate(etapes, 1):
        imp, inc, aj = [], [], []
        ici = lieux.get(x["acteur"], initial["lieu"])
        if x["de"] and ici and x["de"].casefold() != ici.casefold():
            imp.append(f"l'acteur était à « {ici} », pas à « {x['de']} » : un déplacement est ajouté sans être décrit")
        if x["de"] is None and x["vers"] and ici is None:
            inc.append("position de départ inconnue")
        aj += [r for r in x["requiert"] if r.casefold() not in dispo]
        if aj:
            imp.append("nécessite sans l'avoir obtenu : " + ", ".join(aj))
        deficit = None
        if x["disponible"] is not None:
            if x["duree_min"] is None:
                inc.append("durée minimale inconnue")
            else:
                d = exact(x["duree_min"]) - exact(x["disponible"])
                deficit = rendre(max(d, type(d)(0)))
                if d > 0:
                    imp.append(f"il manque {deficit} s")
        elif x["duree_min"] is not None:
            inc.append("temps disponible inconnu")
        res.append({"etape": i, "action": x["action"], "impossible": imp, "inconnu": inc, "ajouts_implicites": aj, "deficit": deficit,
                    "situation": "impossible telle que décrite" if imp else "indéterminée" if inc else "cohérente"})
        dispo |= {d.casefold() for d in x["donne"]}
        if x["vers"] or x["de"]:
            lieux[x["acteur"]] = x["vers"] or x["de"]
    return res


@operation("M38.3", Continuite)
def continuite(op: Op, e: Continuite) -> Sortie:
    s1, res = op.section(1), {}
    for h, es in _sc(op).items():
        ps = rejouer_pas(s1["initial"], es)
        cs = []
        for p, x in zip(ps, es):
            if x["disponible"] is not None and x["duree_min"] is not None:
                cs += [{"id": f"duree{p['etape']}", "de": f"d{p['etape']}", "vers": f"f{p['etape']}", "min": x["duree_min"], "max": x["duree_max"]}, {"id": f"disponible{p['etape']}", "de": f"d{p['etape']}", "vers": f"f{p['etape']}", "min": 0, "max": x["disponible"]}]
        code = op.calcul("contraintes", contraintes.VERSION, {"hypothese": h, "contraintes": cs}, contraintes.resoudre(cs), f"Durées de {h}") if cs else None
        res[h] = {"pas": ps, "calcul": code, "situation": "impossible telle que décrite" if any(p["impossible"] for p in ps) else "indéterminée" if any(p["inconnu"] for p in ps) else "cohérente"}
    return Sortie({"controles": res}, alertes=[f"{h}, étape {p['etape']} : {i}." for h, r in res.items() for p in r["pas"] for i in p["impossible"]])


class Essai(Entree):
    hypothese: str = Field(title="Hypothèse", json_schema_extra={"objets": ["H"]})
    favorable: dict[str, Exact] = Field(default={}, title="Durée minimale la plus favorable", description="Par numéro d'étape, en secondes")
    defavorable: dict[str, Exact] = Field(default={}, title="Durée minimale la moins favorable encore soutenable")
    justification: str = Field(min_length=5, title="Pourquoi ces bornes restent soutenables")
    auxiliaires: list[str] = Field(default=[], title="Hypothèses ajoutées après coup")


class Essais(Entree):
    essais: list[Essai] = Field(min_length=1, title="Variantes")


@operation("M38.4", Essais)
def essais(op: Op, e: Essais) -> Sortie:
    s1, sc, res = op.section(1), _sc(op), []
    op.section(3)
    for x in e.essais:
        if x.hypothese not in sc:
            raise Invalide(f"Hypothèse inconnue : {x.hypothese}.")
        sit = {}
        for nom, ch in (("favorable", x.favorable), ("defavorable", x.defavorable)):
            es = [dict(y) for y in sc[x.hypothese]]
            for k, v in ch.items():
                if not k.isdigit() or not 1 <= int(k) <= len(es):
                    raise Invalide(f"{x.hypothese} : étape inconnue « {k} ».")
                es[int(k) - 1]["duree_min"] = v
            ps = rejouer_pas(s1["initial"], es)
            sit[nom] = {"situation": "impossible telle que décrite" if any(p["impossible"] for p in ps) else "indéterminée" if any(p["inconnu"] for p in ps) else "cohérente", "deficits": {str(p["etape"]): p["deficit"] for p in ps if p["deficit"]}}
        for k in set(x.favorable) & set(x.defavorable):
            if exact(x.favorable[k]) > exact(x.defavorable[k]):
                raise Invalide(f"{x.hypothese}, étape {k} : la variante favorable demande plus de temps que la défavorable.")
        res.append({**x.model_dump(mode="json"), **sit, "sensible": sit["favorable"]["situation"] != sit["defavorable"]["situation"], "cout_explicatif": len(x.auxiliaires)})
    return Sortie({"essais": res}, alertes=[f"{r['hypothese']} : {r['cout_explicatif']} hypothèse(s) ajoutée(s) après coup." for r in res if r["cout_explicatif"]])


class Diverger(Entree):
    test: str = Field(min_length=5, title="Observation ou test qui départagerait")
    meme_observations: list[str] = Field(default=[], title="Observations compatibles avec les deux", json_schema_extra={"widget": "ref:A"})


@operation("M38.5", Diverger)
def diverger(op: Op, e: Diverger) -> Sortie:
    (h1, a), (h2, b) = _sc(op).items()
    op.section(3)
    for x in e.meme_observations:
        op.objet(x, "A")
    cle = lambda x: tuple((x[k] or "").casefold() for k in ("action", "acteur", "de", "vers"))  # noqa: E731
    obs = lambda x: (x["observable"] or "").casefold()  # noqa: E731
    long_ = max(len(a), len(b))
    at = lambda es, i: es[i] if i < len(es) else None  # noqa: E731
    interne = next((i + 1 for i in range(long_) if at(a, i) is None or at(b, i) is None or cle(a[i]) != cle(b[i])), None)
    visible = next((i + 1 for i in range(long_) if (obs(at(a, i)) if at(a, i) else "") != (obs(at(b, i)) if at(b, i) else "")), None)
    if interne is None:
        raise Invalide("Les deux scénarios sont identiques : il n'y a rien à départager.")
    if visible is None:
        raise EnAttente("Les scénarios diffèrent sans rien d'observable. Décrivez au moins un observable qui les distingue.")
    return Sortie({**e.model_dump(), "divergence_interne": interne, "divergence_observable": visible,
                   "observables": {h1: (at(a, visible - 1) or {}).get("observable"), h2: (at(b, visible - 1) or {}).get("observable")}})


@vues("M38")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        c, m = (art.sortie(3) or {}).get("controles", {}), {(x["hypothese"], x["etape"]): x["statut"] for x in (art.sortie(2) or {}).get("marques", [])}
        cotes = []
        for s in s1["scenarios"]:
            ps = c.get(s["hypothese"], {}).get("pas", [])
            cotes.append({"titre": s["hypothese"], "blocs": [{"type": "tableau", "titre": "Déroulement", "colonnes": ["N°", "Action", "De, vers", "Statut", "Contrôle"],
                          "lignes": [[i, x["action"], f"{x['de'] or '?'}, {x['vers'] or '?'}", m.get((s["hypothese"], i)), "; ".join(ps[i - 1]["impossible"] + ps[i - 1]["inconnu"]) or ps[i - 1]["situation"] if ps else None] for i, x in enumerate(s["etapes"], 1)]}]})
        res.append({"type": "comparaison", "titre": "Les deux déroulements", "gauche": cotes[0], "droite": cotes[1]})
        pistes = []
        for s in s1["scenarios"]:
            t, els, connu = exact(0), [], True
            for x in s["etapes"]:
                d = x["duree_min"]
                els.append({"libelle": x["action"], "min": float(t) if connu else None, "max": float(t + exact(d)) if connu and d is not None else None, "suppose": True})
                connu = connu and d is not None
                t += exact(d) if d is not None else 0
            pistes.append({"nom": s["hypothese"], "elements": els})
        res.append({"type": "frise", "titre": "Durées minimales cumulées", "origine": None, "unite": "s", "pistes": pistes})
    if s5 := art.sortie(5):
        res.append({"type": "tableau", "titre": "Premier point qui les départage", "colonnes": ["Hypothèse", "Observable"], "lignes": [[{"ref": h}, o] for h, o in s5["observables"].items()] + [["Test", s5["test"]]]})
    return res
