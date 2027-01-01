"""M18 • Raccorder les horloges. Crée les horloges HOR, les calibre, et corrige les événements E qui en dépendent.

Convention pour tous les modules : un E sans `horloge` est en heure de référence. Un E qui porte une `horloge` est
- corrigé, si la fiche HOR le liste dans `corrections` : ses bornes sont celles que la calibration a posées, la valeur brute reste dans HOR ;
- brut, sinon : ses bornes sont celles que l'horloge affichait.
`lire_evenement` donne dans tous les cas l'heure de référence depuis la valeur brute et la calibration courante, sans jamais corriger deux fois.
"""
from __future__ import annotations

from fractions import Fraction
from typing import Literal

from pydantic import Field, model_validator

from backend.analysis import temps
from backend.analysis.exact import Exact, Intervalle, exact, rendre
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import (
    Artefact,
    Entree,
    Op,
    Sortie,
    etat_operation,
    operation,
    vues,
)
from backend.modules.m17_heures import CITATION, Duree, Heure, Justifie, appui, calculer
from backend.storage import depot
from backend.storage.models import OperationMethode

ZERO = Intervalle(Fraction(0), Fraction(0))

# --- Lecture partagée avec M19 et M20 --------------------------------------------------------------


def decalage_origines(depuis: str, vers: str, fuseau: str | None = None) -> Fraction:
    """Secondes à ajouter à un temps compté depuis `depuis` pour le compter depuis `vers`. Une origine sans fuseau prend celui fourni."""
    def completer(o):
        return o if temps.dt.datetime.fromisoformat(o).tzinfo or not fuseau else temps.dt.datetime.fromisoformat(o).replace(tzinfo=temps.fuseau(fuseau)).isoformat()
    return calculer(temps.secondes_entre, completer(vers), completer(depuis))


def _bornes(d: dict) -> Intervalle:
    return Intervalle.de(d["min"], d["max"])


def correction_pour(hor: dict, brut: Intervalle) -> dict:
    """Correction valable à l'heure affichée. `periode` est le rang de la période stable unique qui contient la lecture, sinon None."""
    stables = [i for i, p in enumerate(hor["periodes"]) if p["type"] == "stable" and _dans(brut, p)]
    if stables:
        return {"periode": stables[0], "correction": _bornes(hor["periodes"][stables[0]])}
    touchees = [p for p in hor["periodes"] if (brut.max is None or p["debut"] is None or brut.max >= exact(p["debut"]))
                and (brut.min is None or p["fin"] is None or brut.min <= exact(p["fin"]))]
    ivs = [_bornes(p) for p in touchees]
    return {"periode": None, "correction": Intervalle(min(i.min for i in ivs), max(i.max for i in ivs))}


def _dans(brut: Intervalle, p: dict) -> bool:
    return ((p["debut"] is None or (brut.min is not None and brut.min >= exact(p["debut"])))
            and (p["fin"] is None or (brut.max is not None and brut.max <= exact(p["fin"]))))


def convertir(hor: dict, brut: Intervalle) -> dict:
    """Heure de référence d'une lecture. L'erreur propre à la lecture (marge) est séparée de l'erreur commune de l'horloge."""
    if hor["deja_corrige"]:
        return {"periode": None, "correction": ZERO, "marge": ZERO, "reference": brut}
    c, marge = correction_pour(hor, brut), _bornes(hor["marge"])
    return {**c, "marge": marge, "reference": temps.corriger(brut.plus(marge), c["correction"])}


def reserves_horloge(hor: dict) -> list[str]:
    """Ce qui manque au contrôle de cette horloge. Deux points communs (M18.4) remplacent le décalage supposé et son signe."""
    if hor["deja_corrige"]:
        return []
    signes = {p.get("signe") for p in hor["periodes"]}
    return [t for vrai, t in ((any("hypothese" in p["appuis"] for p in hor["periodes"]), f"décalage de « {hor['nom']} » adopté par hypothèse"),
                              ("non_verifie" in signes, f"signe du décalage de « {hor['nom']} » non vérifié"),
                              ("desaccord" in signes, f"décalage de « {hor['nom']} » contredit par l'événement de contrôle")) if vrai]


def lire_evenement(op: Op, code: str) -> dict:
    """Bornes de référence d'un E à sa révision courante, avec ce qu'il partage avec son horloge.

    Clés : code, libelle, origine, inclus, reference (Intervalle), horloge, periode, lecture (brut + marge, dans le temps de l'horloge),
    correction, statut (« reference », « corrige », « non_calibre »).
    """
    v = op.objet(code, "E")
    d, base = v.donnees, {"code": code, "libelle": v.donnees["libelle"], "origine": v.donnees["origine"], "inclus": v.donnees["bornes_incluses"], "donnees": v.donnees}
    ici = Intervalle.de(d["min_s"], d["max_s"])
    if not d["horloge"]:
        return {**base, "reference": ici, "horloge": None, "periode": None, "lecture": None, "correction": None, "statut": "reference"}
    hor = op.objet(d["horloge"], "HOR").donnees
    suivi = hor["corrections"].get(code)
    if suivi:
        if (d["min_s"], d["max_s"]) != (suivi["pose"]["min"], suivi["pose"]["max"]):
            raise EnAttente(f"{code} a été modifié après sa correction par {d['horloge']} : reprenez M18.5 en indiquant sa valeur brute.", ref=code)
        ici = _bornes(suivi["brut"])
    if hor["deja_corrige"]:
        return {**base, "reference": ici, "horloge": d["horloge"], "periode": None, "lecture": None, "correction": None, "statut": "reference"}
    if not hor["periodes"]:
        raise EnAttente(f"{code} porte une heure brute de {d['horloge']}, dont le décalage n'est pas établi (M18.2).", ref=code)
    vers_hor = decalage_origines(d["origine"], hor["origine"], hor["fuseau"])
    c = convertir(hor, _glisser(ici, vers_hor))
    return {**base, "reference": _glisser(c["reference"], -vers_hor), "horloge": d["horloge"], "periode": c["periode"], "lecture": ici.plus(c["marge"]),
            "correction": c["correction"], "statut": "corrige"}


def _glisser(iv: Intervalle, s: Fraction) -> Intervalle:
    return iv.plus(Intervalle(s, s))


# --- Écriture de l'horloge -------------------------------------------------------------------------

def _reviser(op: Op, code: str, donnees: dict) -> None:
    """Révise un objet créé par cette fiche ou corrigé par elle, en gardant ses dépendances et en ajoutant celles de l'opération.

    Les opérations précédentes de la même fiche ne deviennent pas « à réexaminer » pour autant : on vient de s'appuyer dessus.
    """
    k = int(op.definition.id.split(".")[1])
    avant = {f"{op.art.module}.{i}": None for i in range(1, k)}
    for o in avant:
        e = op.ctx.db.get(OperationMethode, (op.ctx.case.id, o))
        avant[o] = (e.etat, e.motif) if e and all(s.split("#")[0] == op.art.code for s in e.sorties) else None
    deps = [depot.Dep(d["ref"], d["nature"]) for d in depot.dependances(op.ctx, code)]
    deps += [d for d in op.deps if d.nature != "perimetre" and d.ref != code and not d.ref.startswith(("E", "CALC"))]
    op.reviser(code, donnees, deps=deps)
    for o, x in avant.items():
        if x:
            etat_operation(op.ctx, o, *x)


def maj_horloge(op: Op, code: str, **changements) -> list[dict]:
    """Nouvelle révision de l'horloge, puis recalcul depuis la valeur brute de chaque événement qu'elle corrige."""
    hor = {**op.objet(code, "HOR").donnees, **changements}
    suites, nouv = [], {}
    for e, suivi in hor["corrections"].items():
        d = op.objet(e, "E").donnees
        if d["horloge"] != code or (d["min_s"], d["max_s"]) != (suivi["pose"]["min"], suivi["pose"]["max"]):
            suites.append({"evenement": e, "etat": "modifie_ailleurs"})
            nouv[e] = suivi
            continue
        s = decalage_origines(d["origine"], hor["origine"], hor["fuseau"])
        r = _glisser(convertir(hor, _glisser(_bornes(suivi["brut"]), s))["reference"], -s)
        nouv[e] = {**suivi, "pose": _pose(r)}
        if nouv[e]["pose"] != suivi["pose"]:
            suites.append({"evenement": e, "etat": "recalcule", "avant": suivi["pose"], "apres": nouv[e]["pose"]})
    hor["corrections"] = nouv
    _reviser(op, code, hor)
    for s in suites:
        if s["etat"] == "recalcule":
            _poser(op, s["evenement"], code, nouv[s["evenement"]]["pose"])
    return suites


def _poser(op: Op, e: str, hor: str, pose: dict) -> None:
    op.dependre(hor)
    _reviser(op, e, {**op.objet(e, "E").donnees, "min_s": pose["min"], "max_s": pose["max"], "horloge": hor})


def _pose(r: Intervalle) -> dict:
    """Bornes telles que l'événement E les conserve : des chaînes exactes."""
    return {"min": None if r.min is None else str(rendre(r.min)), "max": None if r.max is None else str(rendre(r.max))}


def _hor(op: Op) -> tuple[str, dict]:
    code = op.section(1)["horloge"]
    return code, op.objet(code, "HOR").donnees


def _table(hor: dict, lectures: list[dict]) -> list[dict]:
    """Table brute et corrigée, une ligne par lecture et par variante de calendrier encore ouverte."""
    res = []
    for x in lectures:
        for v in x["variantes"]:
            b = exact(v["brut_s"])
            c = convertir(hor, Intervalle(b, b)) if hor["periodes"] or hor["deja_corrige"] else None
            r = c and c["reference"]
            res.append({"cle": x["cle"], "libelle": x["libelle"], "citation": x["citation"], "brut_s": v["brut_s"], "brut": temps.afficher_heure(x["affichage_s"]), "variante": v["iso"],
                        "min_s": r and rendre(r.min), "max_s": r and rendre(r.max),
                        "reference": r and [temps.iso_depuis(hor["origine"], r.min), temps.iso_depuis(hor["origine"], r.max)],
                        "heure_min": r and _murale(hor, r.min), "heure_max": r and _murale(hor, r.max)})
    return res


def _murale(hor: dict, s: Fraction) -> str:
    """Heure murale de l'instant dans le fuseau de l'horloge, avec le décalage de jour depuis l'origine."""
    o = temps.dt.datetime.fromisoformat(hor["origine"])
    d = temps.dt.datetime.fromisoformat(temps.iso_depuis(hor["origine"], int(s // 1))).astimezone(temps.fuseau(hor["fuseau"]))
    return temps.afficher_heure((d.date() - o.date()).days * 86400 + d.hour * 3600 + d.minute * 60 + d.second + s % 1)


# --- M18.1 -----------------------------------------------------------------------------------------

class Lecture(Entree):
    cle: str = Field(min_length=1, title="Nom court")
    affichage: Heure = Field(title="Heure affichée", description="Telle que l'appareil la montre, sans correction. Après minuit : « 0 h 10 (+1 j) »")
    libelle: str = Field(min_length=2, title="Ce que montre l'appareil")
    citation: str = Field(title="Passage", json_schema_extra=CITATION)
    lecture: Literal["avant_changement", "apres_changement"] | None = Field(None, title="Si l'heure est ambiguë", description="Avant ou après le changement d'heure, seulement si une pièce le dit")


class Origine(Entree):
    nom: str = Field(min_length=2, title="Horloge ou appareil")
    date: str = Field(title="Date d'origine", description="AAAA-MM-JJ, l'origine commune est 0 h ce jour-là", pattern=r"^\d{4}-\d\d-\d\d$")
    fuseau: str = Field("Europe/Paris", title="Fuseau historique", description="Nom IANA, par exemple Europe/Paris")
    lectures: list[Lecture] = Field(min_length=1, title="Heures lues")
    ordre_ecrit: bool = Field(False, title="Les lectures se suivent", description="Un retour en arrière est alors lu comme un passage à minuit, et signalé")


@operation("M18.1", Origine)
def origine_commune(op: Op, e: Origine) -> Sortie:
    if len({x.cle for x in e.lectures}) != len(e.lectures):
        raise Invalide("Deux lectures portent le même nom court.")
    zero = calculer(temps.instants_locaux, e.date, 0, e.fuseau)["variantes"][0]
    heures = [exact(x.affichage) for x in e.lectures]
    deroule = temps.derouler(heures) if e.ordre_ecrit else [{"secondes": h, "minuit_suppose": False} for h in heures]
    lignes, alertes, ouvertes = [], [], []
    for x, h in zip(e.lectures, deroule, strict=True):
        loc = calculer(temps.instants_locaux, e.date, h["secondes"], e.fuseau)
        vs = [{"iso": v["iso"], "pli": v["pli"], "brut_s": rendre(v["utc_s"] - zero["utc_s"])} for v in loc["variantes"]]
        if loc["statut"] == "unique" and x.lecture:
            raise Invalide(f"« {x.cle} » n'est pas ambiguë : rien à choisir.")
        if x.lecture:
            vs = [v for v in vs if v["pli"] == (x.lecture == "apres_changement")]
        elif len(vs) > 1:
            ouvertes.append(x.cle)
        if h["minuit_suppose"]:
            alertes.append(f"« {x.cle} » est lue le lendemain, car elle précède l'heure d'avant dans la pièce.")
        if loc["statut"] == "inexistante":
            alertes.append(f"« {x.cle} » n'existe pas dans ce fuseau ce jour-là : appareil resté à l'ancienne heure, ou erreur de relevé ? À revoir.")
        lignes.append({"cle": x.cle, "libelle": x.libelle, "citation": op.citer(x.citation)["ref"], "affichage_s": rendre(h["secondes"]), "calendrier": loc["statut"],
                       "minuit_suppose": h["minuit_suppose"], "variantes": vs})
    deja = op.art.sortie(1)
    donnees = {"nom": e.nom, "origine": zero["iso"], "fuseau": e.fuseau, "deja_corrige": None, "periodes": [], "marge": {"min": 0, "max": 0}, "corrections": {}, "fiche": op.art.code}
    if deja:
        code = deja["horloge"]
        ancien = op.objet(code, "HOR").donnees
        if ancien["corrections"] and ancien["origine"] != zero["iso"]:
            raise Invalide(f"{code} corrige déjà {', '.join(ancien['corrections'])} : son origine ne se change plus.")
        maj_horloge(op, code, nom=e.nom, origine=zero["iso"], fuseau=e.fuseau)
    else:
        code = op.creer("HOR", donnees, titre=e.nom, etat="a_calibrer", deps=[x["citation"] for x in lignes]).code
    return Sortie({"horloge": code, "nom": e.nom, "origine": zero["iso"], "fuseau": e.fuseau, "lectures": lignes}, "partielle" if ouvertes else "realisee",
                  f"Heures à deux lectures possibles : {', '.join(ouvertes)}" if ouvertes else "", alertes, titre=f"Horloge {e.nom}")


# --- M18.2 -----------------------------------------------------------------------------------------

class Observation(Entree):
    """Un même instant, lu sur l'appareil et sur la référence."""
    affichage: Heure = Field(title="Heure affichée par l'appareil")
    reference_min: Heure = Field(title="Heure de référence, au plus tôt")
    reference_max: Heure = Field(title="Heure de référence, au plus tard")

    @model_validator(mode="after")
    def _ordre(self):
        if exact(self.reference_max) < exact(self.reference_min):
            raise ValueError("bornes de référence inversées")
        return self

    def intervalles(self) -> tuple[Intervalle, Intervalle]:
        return Intervalle.de(self.affichage, self.affichage), Intervalle.de(self.reference_min, self.reference_max)


class Controle(Observation):
    libelle: str = Field(min_length=3, title="Événement commun connu")
    citation: str = Field(title="Passage", json_schema_extra=CITATION)


class Decalage(Justifie):
    sens: Literal["retarde", "avance"] | None = Field(None, title="L'appareil…", description="Retarde : il affiche une heure plus petite que la référence")
    ecart_min: Duree | None = Field(None, title="Écart minimal")
    ecart_max: Duree | None = Field(None, title="Écart maximal")
    observation: Observation | None = Field(None, title="Ou bien : un instant lu sur les deux")
    controle: Controle | None = Field(None, title="Contrôle du signe", description="Un autre événement dont l'heure de référence est connue")


@operation("M18.2", Decalage)
def decalage(op: Op, e: Decalage) -> Sortie:
    code, _ = _hor(op)
    if (e.observation is None) == (e.sens is None):
        raise Invalide("Donnez soit le sens et l'écart, soit un instant lu sur l'appareil et sur la référence.")
    source = appui(op, e, "Décalage")
    if e.observation:
        aff, ref = e.observation.intervalles()
        corr = temps.correction(ref, aff)
    else:
        if e.ecart_min is None or e.ecart_max is None:
            raise EnAttente("Il manque une borne de l'écart : un décalage sans marge écrite ne s'invente pas.")
        corr = Intervalle.de(e.ecart_min, e.ecart_max)
        if corr.vide:
            raise Invalide("Écart minimal supérieur à l'écart maximal.")
        corr = corr if e.sens == "retarde" else corr.oppose()
    signe, alertes = "non_verifie", []
    if e.controle:
        op.citer(e.controle.citation)
        signe = temps.verifier_signe(corr, *e.controle.intervalles())
        if signe == "inverse":
            raise Invalide(f"Signe inversé : sur « {e.controle.libelle} », seul le décalage opposé donne l'heure connue. {temps.CONVENTION}.")
        if signe == "desaccord":
            alertes.append(f"« {e.controle.libelle} » ne confirme ni ce décalage ni son opposé : calibration à reprendre.")
    bornes = {"min": rendre(corr.min), "max": rendre(corr.max)}
    suites = maj_horloge(op, code, periodes=[{"type": "stable", "debut": None, "fin": None, **bornes, "appuis": [source["ref"] or "hypothese", *(["hypothese"] if source["ref"] and source["hypothese"] else [])], "atteste": None, "signe": signe}])
    table = _table(op.objet(code).donnees, op.section(1)["lectures"])
    op.calcul("horloge", temps.VERSION, {"correction": bornes, "lectures": [[x["cle"], x["brut_s"]] for x in table]},
              {"table": [[x["cle"], x["min_s"], x["max_s"]] for x in table]}, "Conversion des heures affichées",
              reserves=reserves_horloge(op.objet(code).donnees))
    return Sortie({"correction": bornes, "convention": temps.CONVENTION, "source": source, "signe": signe, "controle": e.controle and e.controle.libelle,
                   "table": table, "evenements_recalcules": suites}, "realisee" if signe == "confirme" else "partielle",
                  {"non_verifie": "Signe non vérifié sur un événement commun connu.", "desaccord": "L'événement de contrôle contredit le décalage."}.get(signe, ""), alertes)


# --- M18.3 -----------------------------------------------------------------------------------------

Erreur = Literal["precision", "derive", "latence", "arrondi"]
ERREURS = ("precision", "derive", "latence", "arrondi")


class Composante(Justifie):
    type: Erreur = Field(title="Erreur")
    connue: bool = Field(True, title="Bornes connues")
    min: Exact | None = Field(None, title="À ajouter au moins", description="Secondes signées à ajouter à l'heure affichée, par exemple -1")
    max: Exact | None = Field(None, title="À ajouter au plus", description="Secondes signées, par exemple 1")


class Separer(Justifie):
    composantes: list[Composante] = Field([], title="Erreurs propres à chaque lecture", description="Le réglage commun vient de M18.2 et ne se compte pas une seconde fois")
    export_corrige: Literal["oui", "non", "inconnu"] = Field(title="Correction déjà intégrée dans l'export ?", description="Le passage source ci-dessus doit le dire")


@operation("M18.3", Separer)
def separer(op: Op, e: Separer) -> Sortie:
    reglage = op.section(2)["correction"]
    code, _ = _hor(op)
    source = appui(op, e, "État de l'export") if e.export_corrige != "inconnu" else {"ref": None, "hypothese": False}
    if e.export_corrige == "oui" and not source["ref"]:
        raise Invalide("Une correction déjà intégrée se prouve par une pièce : indiquez le passage.")
    lignes, marge = {}, ZERO
    for c in e.composantes:
        if c.type in lignes:
            raise Invalide(f"Erreur « {c.type} » donnée deux fois.")
        if not c.connue:
            lignes[c.type] = {"type": c.type, "connue": False, "min": None, "max": None, "source": None}
            continue
        if c.min is None or c.max is None:
            raise Invalide(f"Erreur « {c.type} » : donnez ses deux bornes, ou déclarez-la inconnue.")
        iv = calculer(Intervalle.de, c.min, c.max)
        if iv.vide:
            raise Invalide(f"Erreur « {c.type} » : bornes inversées.")
        marge = marge.plus(iv)
        lignes[c.type] = {"type": c.type, "connue": True, "min": rendre(iv.min), "max": rendre(iv.max), "source": appui(op, c, f"Erreur « {c.type} »")}
    total = {"min": rendre(marge.min), "max": rendre(marge.max)}
    deja = {"oui": True, "non": False, "inconnu": None}[e.export_corrige]
    suites = maj_horloge(op, code, marge=total, deja_corrige=deja)
    hor, lect = op.objet(code).donnees, op.section(1)["lectures"]
    absentes = [t for t in ERREURS if not lignes.get(t, {}).get("connue")]
    motifs = ([f"Erreurs non bornées : {', '.join(absentes)}"] if absentes else []) + (["On ignore si l'export est déjà corrigé"] if deja is None else [])
    res = {"reglage_commun": reglage, "composantes": [lignes.get(t) or {"type": t, "connue": False, "min": None, "max": None, "source": None} for t in ERREURS],
           "marge_par_lecture": total, "export_corrige": e.export_corrige, "source_export": source, "table": _table(hor, lect), "evenements_recalcules": suites}
    alertes = []
    if deja:
        alertes.append("L'export est déjà corrigé : la correction n'est pas appliquée une seconde fois.")
    if deja is None:
        res["variante_deja_corrigee"] = _table({**hor, "deja_corrige": True}, lect)
    if lignes.get("precision", {}).get("connue") and lignes.get("arrondi", {}).get("connue"):
        alertes.append("Précision et arrondi sont tous deux bornés : vérifiez qu'il ne s'agit pas de la même erreur.")
    return Sortie(res, "partielle" if motifs else "realisee", ". ".join(motifs), alertes)


# --- M18.4 -----------------------------------------------------------------------------------------

class PointCommun(Observation):
    nom: str = Field(min_length=1, title="Repère commun")
    citation: str = Field(title="Passage", json_schema_extra=CITATION)
    famille: str | None = Field(None, title="Famille d'origine", json_schema_extra={"widget": "ref:G"})


class Calibrer(Entree):
    points: list[PointCommun] = Field(min_length=1, title="Points communs")


def _ecoule(hor: dict, mural: Intervalle) -> Intervalle:
    """Heures murales vers secondes réellement écoulées depuis l'origine. Un point commun ambigu ne calibre rien."""
    res = []
    for s in (mural.min, mural.max):
        loc = calculer(temps.instants_locaux, hor["origine"][:10], s, hor["fuseau"])
        if loc["statut"] != "unique":
            raise Invalide(f"{temps.afficher_heure(s)} est une heure {loc['statut']} ce jour-là : ce point commun ne peut pas servir de contrôle.")
        res.append(temps.secondes_entre(hor["origine"], loc["variantes"][0]["iso"]) + s % 1)
    return Intervalle(*res)


@operation("M18.4", Calibrer)
def calibrer(op: Op, e: Calibrer) -> Sortie:
    code, hor = _hor(op)
    if len({p.nom for p in e.points}) != len(e.points):
        raise Invalide("Deux points communs portent le même nom.")
    pts, origines = [], {}
    for p in e.points:
        ref = op.citer(p.citation)["ref"]
        if p.famille:
            op.objet(p.famille, "G", nature="famille")
        origines.setdefault(p.famille or ref, []).append(p.nom)
        aff, r = (_ecoule(hor, x) for x in p.intervalles())
        pts.append({"nom": p.nom, "affichage": aff, "reference": r, "ref": ref})
    brutes = calculer(temps.calibrer, pts)
    refs, documente = {p["nom"]: p["ref"] for p in pts}, op.section(2)["correction"]
    doc, alertes = _bornes(documente), []
    stables = [p for p in brutes if p["type"] == "stable"]
    if len(stables) == 1:
        commun = stables[0]["correction"].inter(doc)
        if commun.vide:
            raise Invalide("Les points communs contredisent le décalage de M18.2 : corrigez l'un ou l'autre avant de calibrer.",
                           points=stables[0]["correction"].json(), m18_2=documente)
        stables[0]["correction"] = commun
    else:
        alertes.append(f"Le décalage change : {len(stables)} périodes de calibration, sans correction unique.")
    periodes = [{"type": p["type"], "debut": None if i == 0 else rendre(p["debut"]), "fin": None if i == len(brutes) - 1 else rendre(p["fin"]), "min": rendre(p["correction"].min),
                 "max": rendre(p["correction"].max), "appuis": [refs[n] for n in p["points"]], "atteste": [rendre(p["debut"]), rendre(p["fin"])]} for i, p in enumerate(brutes)]
    suites = maj_horloge(op, code, periodes=periodes)
    lect = op.section(1)["lectures"]
    bruts = [exact(x["variantes"][0]["brut_s"]) for x in lect]
    debut, fin = min(p["affichage"].min for p in pts), max(p["affichage"].max for p in pts)
    hors = [x["cle"] for x, b in zip(lect, bruts, strict=True) if not debut <= b <= fin]
    for nom, groupe in origines.items():
        if len(groupe) > 1:
            alertes.append(f"{', '.join(groupe)} viennent de la même origine ({nom}) : un seul contrôle indépendant.")
    motifs = ([f"Lectures non encadrées par deux points communs : {', '.join(hors)}"] if hors else []) + (["Un seul contrôle indépendant"] if len(origines) < 2 else [])
    table = _table(op.objet(code).donnees, lect)
    op.calcul("calibration", temps.VERSION, {"points": [{"nom": p["nom"], "affichage": p["affichage"].json(), "reference": p["reference"].json()} for p in pts], "m18_2": documente},
              {"periodes": [{k: p[k] for k in ("type", "debut", "fin", "min", "max")} for p in periodes]}, "Périodes de calibration")
    return Sortie({"periodes": periodes, "controles_independants": len(origines), "non_encadrees": hors, "table": table, "evenements_recalcules": suites},
                  "partielle" if motifs else "realisee", ". ".join(motifs), alertes)


# --- M18.5 -----------------------------------------------------------------------------------------

class Paire(Entree):
    premiere: str = Field(title="Première lecture")
    seconde: str = Field(title="Seconde lecture")


class ACorriger(Entree):
    evenement: str = Field(title="Événement", json_schema_extra={"widget": "ref:E"})
    lecture: str | None = Field(None, title="Lecture correspondante", description="Nom court de M18.1. Vide : les bornes actuelles de l'événement sont l'heure affichée")


class Partager(Entree):
    paires: list[Paire] = Field([], title="Lectures de la même horloge à comparer")
    evenements: list[ACorriger] = Field([], title="Événements à mettre en heure de référence")


def _lecture(s1: dict, cle: str) -> tuple[dict, Intervalle]:
    x = next((x for x in s1["lectures"] if x["cle"] == cle), None)
    if x is None:
        raise Invalide(f"Lecture inconnue : {cle}.")
    if len(x["variantes"]) > 1:
        raise EnAttente(f"« {cle} » a deux instants possibles : choisissez la lecture en M18.1.")
    b = exact(x["variantes"][0]["brut_s"])
    return x, Intervalle(b, b)


@operation("M18.5", Partager)
def partager(op: Op, e: Partager) -> Sortie:
    if not e.paires and not e.evenements:
        raise Invalide("Donnez au moins une paire de lectures ou un événement à corriger.")
    s1 = op.section(1)
    op.section(2)
    code, hor = _hor(op)
    diffs, alertes = [], []
    for p in e.paires:
        if p.premiere == p.seconde:
            raise Invalide("Une lecture ne se compare pas à elle-même.")
        (_, a), (_, b) = _lecture(s1, p.premiere), _lecture(s1, p.seconde)
        ca, cb, marge = convertir(hor, a), convertir(hor, b), _bornes(hor["marge"])
        partage = hor["deja_corrige"] is True or (ca["periode"] is not None and ca["periode"] == cb["periode"])
        d = temps.difference_meme_horloge(a.plus(marge), b.plus(marge), ca["correction"])
        ecart = d["difference"] if partage else cb["reference"].moins(ca["reference"])
        if not partage:
            alertes.append(f"{p.premiere} et {p.seconde} ne sont pas dans une même période stable : le décalage ne s'annule pas.")
        diffs.append({"premiere": p.premiere, "seconde": p.seconde, "decalage_partage": partage, "min": rendre(ecart.min), "max": rendre(ecart.max),
                      "si_independantes": {"min": rendre(d["independants"].min), "max": rendre(d["independants"].max)}})
    faits = []
    if e.evenements and hor["deja_corrige"]:
        raise Invalide(f"L'export de {code} est déjà corrigé (M18.3) : lui appliquer la correction la compterait deux fois.")
    nouv = dict(hor["corrections"])
    for x in e.evenements:
        d = op.objet(x.evenement, "E").donnees
        suivi = nouv.get(x.evenement)
        if d["horloge"] not in (None, code):
            raise Invalide(f"{x.evenement} dépend déjà de l'horloge {d['horloge']}.")
        intact = suivi and d["horloge"] == code and (d["min_s"], d["max_s"]) == (suivi["pose"]["min"], suivi["pose"]["max"])
        s = decalage_origines(d["origine"], hor["origine"], hor["fuseau"])
        if x.lecture:
            _, lu = _lecture(s1, x.lecture)
            brut = _glisser(lu, -s)
        elif intact:
            brut = _bornes(suivi["brut"])  # déjà corrigé : on repart de la valeur brute
            alertes.append(f"{x.evenement} était déjà corrigé : la correction n'est pas ajoutée une seconde fois.")
        elif suivi:
            raise EnAttente(f"{x.evenement} a changé depuis sa correction : rattachez-le à une lecture de M18.1 pour donner sa valeur brute.")
        else:
            brut = Intervalle.de(d["min_s"], d["max_s"])
        r = _glisser(convertir(hor, _glisser(brut, s))["reference"], -s)
        nouv[x.evenement] = {"brut": {"min": rendre(brut.min), "max": rendre(brut.max)}, "pose": _pose(r)}
        faits.append({"evenement": x.evenement, "libelle": d["libelle"], "brut": nouv[x.evenement]["brut"], "corrige": {"min": rendre(r.min), "max": rendre(r.max)},
                      "origine": d["origine"]})
    if faits:
        _reviser(op, code, {**hor, "corrections": nouv})
        for f in faits:
            d = op.objet(f["evenement"]).donnees
            p = nouv[f["evenement"]]["pose"]
            if (d["min_s"], d["max_s"], d["horloge"]) != (p["min"], p["max"], code):
                _poser(op, f["evenement"], code, p)
    op.calcul("horloge_partagee", temps.VERSION, {"horloge": {k: hor[k] for k in ("periodes", "marge", "deja_corrige")}, "paires": [p.model_dump() for p in e.paires],
                                                  "evenements": [{"code": f["evenement"], "brut": f["brut"]} for f in faits]},
              {"differences": diffs, "corriges": [f["corrige"] for f in faits]}, "Décalage partagé",
              reserves=reserves_horloge(hor) if faits or any(not d["decalage_partage"] for d in diffs) else [])
    return Sortie({"differences": diffs, "evenements": faits, "horloge": code}, alertes=alertes)


@vues("M18")
def _vues(art: Artefact) -> list[dict]:
    s1 = art.sortie(1)
    if not s1:
        return []
    table = next((art.sortie(k)["table"] for k in (4, 3, 2) if art.sortie(k)), None)
    res = []
    if table:
        res.append({"type": "tableau", "titre": "Heures brutes et de référence", "colonnes": ["Lecture", "Affichage", "Passage", "Référence au plus tôt", "Référence au plus tard"],
                    "lignes": [[x["libelle"], x["brut"], {"ref": x["citation"]}, x["heure_min"], x["heure_max"]] for x in table]})
        res.append({"type": "frise", "titre": f"{s1['nom']}, affichage et référence", "origine": s1["origine"], "unite": "s", "pistes": [
            {"nom": s1["nom"], "elements": [{"libelle": x["libelle"], "min": x["min_s"], "max": x["max_s"], "ref": x["citation"], "brut": {"min": x["brut_s"], "max": x["brut_s"]}} for x in table]}]})
    else:
        res.append({"type": "tableau", "titre": "Heures lues, sans correction", "colonnes": ["Lecture", "Affichage", "Passage", "Calendrier"],
                    "lignes": [[x["libelle"], temps.afficher_heure(x["affichage_s"]), {"ref": x["citation"]}, x["calendrier"]] for x in s1["lectures"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "Erreurs séparées", "colonnes": ["Erreur", "Au moins (s)", "Au plus (s)"],
                    "lignes": [["réglage commun", s3["reglage_commun"]["min"], s3["reglage_commun"]["max"]], *[[c["type"], c["min"], c["max"]] for c in s3["composantes"]]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Périodes de calibration (secondes d'affichage)", "colonnes": ["Période", "Attestée de", "à", "Correction min", "Correction max"],
                    "lignes": [[p["type"], *p["atteste"], p["min"], p["max"]] for p in s4["periodes"]]})
    if s5 := art.sortie(5):
        if s5["differences"]:
            res.append({"type": "tableau", "titre": "Écarts entre lectures", "colonnes": ["De", "À", "Écart min (s)", "Écart max (s)", "Décalage commun"],
                        "lignes": [[d["premiere"], d["seconde"], d["min"], d["max"], "s'annule" if d["decalage_partage"] else "ne s'annule pas"] for d in s5["differences"]]})
        if s5["evenements"]:
            res.append({"type": "tableau", "titre": "Événements corrigés", "colonnes": ["Événement", "Brut min", "Brut max", "Référence min", "Référence max"],
                        "lignes": [[{"ref": f["evenement"]}, f["brut"]["min"], f["brut"]["max"], f["corrige"]["min"], f["corrige"]["max"]] for f in s5["evenements"]]})
    return res
