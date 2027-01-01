"""M11 • Croiser accès, information et présence : une colonne par proposition, aucune déduction d'une colonne à l'autre."""
from __future__ import annotations

from typing import Literal

from pydantic import Field

from backend.analysis.couvertures import minimales
from backend.domain.erreurs import Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile, avant, couvre

COLONNES = ("droit_acces", "capacite", "visite", "presence", "connaissance", "action")
Colonne = Literal["droit_acces", "capacite", "visite", "presence", "connaissance", "action"]
LIB = {"droit_acces": "Droit d'accès", "capacite": "Capacité d'entrer", "visite": "Visite antérieure", "presence": "Présence", "connaissance": "Connaissance", "action": "Action constatée"}
C = {"widget": "citation"}


class Role(Entree):
    entite: str = Field(title="Entité", json_schema_extra={"widget": "ref:ENT"})
    role: str = Field(min_length=2, title="Rôle documenté")
    avec: str = Field(min_length=2, title="Lien avec", description="Lieu, organisme ou entité")
    debut: DateCivile | None = Field(None, title="Depuis")
    fin: DateCivile | None = Field(None, title="Jusqu'à")
    citation: str = Field(title="Passage", json_schema_extra=C)


class Roles(Entree):
    roles: list[Role] = Field(min_length=1, title="Rôles et périodes")


@operation("M11.1", Roles)
def roles(op: Op, e: Roles) -> Sortie:
    res = []
    for r in e.roles:
        op.objet(r.entite, "ENT")
        if r.debut and r.fin and avant(r.fin, r.debut):
            raise Invalide(f"{r.entite} : le rôle finit avant de commencer.")
        res.append({**r.model_dump(), "citation": op.citer(r.citation)["ref"]})
    return Sortie({"roles": res}, alertes=[f"{r['entite']} : durée du rôle inconnue." for r in res if not (r["debut"] and r["fin"])], titre="Accès, information et présence")


class Acte(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{2,30}$", title="Identifiant court")
    libelle: str = Field(min_length=3, title="Acte")
    debut: DateCivile = Field(title="Période utile, début")
    fin: DateCivile = Field(title="Période utile, fin")


class Cellule(Entree):
    acte: str = Field(title="Acte")
    entite: str = Field(title="Entité", json_schema_extra={"widget": "ref:ENT"})
    colonne: Colonne = Field(title="Proposition")
    valeur: Literal["oui", "non", "inconnu", "conteste"] = Field(title="Valeur")
    appui: str | None = Field(None, title="Passage", json_schema_extra=C)
    l_appui_montre: Colonne | None = Field(None, title="Ce que le passage montre réellement")
    date: DateCivile | None = Field(None, title="Date de ce que montre le passage")
    objection: str | None = Field(None, title="Objection")


class Propositions(Entree):
    actes: list[Acte] = Field(min_length=1, title="Actes")
    cellules: list[Cellule] = Field(default=[], title="Cellules renseignées")


@operation("M11.2", Propositions)
def propositions(op: Op, e: Propositions) -> Sortie:
    rs = op.section(1)["roles"]
    actes = {a.id: a.model_dump() for a in e.actes}
    for a in e.actes:
        if avant(a.fin, a.debut):
            raise Invalide(f"« {a.libelle} » : période inversée.")
    ents = list(dict.fromkeys(r["entite"] for r in rs))
    cel: dict[str, dict] = {}
    for c in e.cellules:
        if c.acte not in actes:
            raise Invalide(f"Acte inconnu : {c.acte}.")
        op.objet(c.entite, "ENT")
        if c.entite not in ents:
            ents.append(c.entite)
        if c.valeur in ("oui", "non", "conteste") and not (c.appui and c.l_appui_montre):
            raise Invalide(f"{c.entite}, {LIB[c.colonne]} : « {c.valeur} » doit être étayé par un passage. Sinon, « inconnu ».")
        if c.valeur != "inconnu" and c.l_appui_montre != c.colonne:
            raise Invalide(f"{c.entite} : un passage qui montre « {LIB[c.l_appui_montre]} » n'établit pas « {LIB[c.colonne]} ».")
        if c.valeur == "conteste" and not c.objection:
            raise Invalide(f"{c.entite}, {LIB[c.colonne]} : précisez l'objection.")
        p = (actes[c.acte]["debut"], actes[c.acte]["fin"])
        if c.valeur == "oui" and c.colonne in ("presence", "action") and c.date and couvre(p[0], p[1], (c.date, c.date)) is False:
            raise Invalide(f"{c.entite} : la date {c.date} est hors de la période de l'acte.")
        if c.valeur == "oui" and c.colonne == "connaissance" and (not c.date or avant(c.date, p[0]) is not True):
            raise Invalide(f"{c.entite} : une connaissance antérieure exige une date certainement antérieure à l'acte.")
        k = f"{c.acte}|{c.entite}|{c.colonne}"
        if k in cel:
            raise Invalide("Cellule saisie deux fois.")
        cel[k] = {**c.model_dump(), "appui": op.citer(c.appui)["ref"] if c.appui else None}
    mat = []
    for a in actes.values():
        for x in ents:
            ligne = {}
            for col in COLONNES:
                c = cel.get(f"{a['id']}|{x}|{col}")
                ligne[col] = {"valeur": c["valeur"], "appui": c["appui"], "objection": c["objection"], "date": c["date"]} if c else {"valeur": "inconnu", "appui": None, "objection": None, "date": None}
            perimes = [r["role"] for r in rs if r["entite"] == x and couvre(r["debut"], r["fin"], (a["debut"], a["fin"])) is False]
            mat.append({"acte": a["id"], "entite": x, "cellules": ligne, "roles_hors_periode": perimes})
    return Sortie({"actes": list(actes.values()), "matrice": mat}, alertes=[f"{m['entite']} : le rôle « {r} » ne couvre pas « {m['acte']} »." for m in mat for r in m["roles_hors_periode"]])


class Detail(Entree):
    detail: str = Field(min_length=3, title="Détail réputé privé")
    acte: str = Field(title="Acte")
    premiere_diffusion: DateCivile | None = Field(None, title="Première diffusion connue")
    citation_diffusion: str | None = Field(None, title="Passage de cette diffusion", json_schema_extra=C)
    destinataires: list[str] = Field(default=[], title="Destinataires possibles")
    connaissance_anterieure: str | None = Field(None, title="Preuve d'une connaissance antérieure", json_schema_extra=C)
    date_connaissance: DateCivile | None = Field(None, title="Date de cette connaissance")


class Details(Entree):
    details: list[Detail] = Field(min_length=1, title="Détails")


@operation("M11.3", Details)
def details(op: Op, e: Details) -> Sortie:
    actes = {a["id"]: a for a in op.section(2)["actes"]}
    res = []
    for d in e.details:
        if d.acte not in actes:
            raise Invalide(f"Acte inconnu : {d.acte}.")
        if d.premiere_diffusion and not d.citation_diffusion:
            raise Invalide(f"« {d.detail} » : la diffusion doit être rattachée à un passage.")
        x = d.model_dump()
        for k in ("citation_diffusion", "connaissance_anterieure"):
            x[k] = op.citer(x[k])["ref"] if x[k] else None
        deb = actes[d.acte]["debut"]
        public_avant = avant(d.premiere_diffusion, deb) if d.premiere_diffusion else None
        ant = bool(d.connaissance_anterieure and d.date_connaissance and avant(d.date_connaissance, deb))
        x["constat"] = ("déjà public avant l'acte : le détail ne distingue personne" if public_avant else "connaissance antérieure documentée" if ant
                        else "diffusé après l'acte : la connaissance préalable reste indéterminée" if public_avant is False else "connaissance préalable indéterminée")
        x["etat"] = "public" if public_avant else "oui" if ant else "inconnu"
        res.append(x)
    return Sortie({"details": res})


class Critere(Entree):
    acte: str = Field(title="Acte")
    necessaires: list[Colonne] = Field(min_length=1, title="Propositions nécessaires à cet acte")


class Croiser(Entree):
    criteres: list[Critere] = Field(min_length=1, title="Critères par acte")


@operation("M11.4", Croiser)
def croiser(op: Op, e: Croiser) -> Sortie:
    mat = op.section(2)["matrice"]
    res = []
    for c in e.criteres:
        ls = [m for m in mat if m["acte"] == c.acte]
        if not ls:
            raise Invalide(f"Acte inconnu : {c.acte}.")
        for m in ls:
            vs = {k: m["cellules"][k]["valeur"] for k in c.necessaires}
            non = [k for k, v in vs.items() if v == "non"]
            ouverts = [k for k, v in vs.items() if v in ("inconnu", "conteste")]
            res.append({"acte": c.acte, "entite": m["entite"], "situation": "un critère est contredit" if non else "indéterminée" if ouverts else "critères documentés",
                        "contredits": non, "ouverts": ouverts, "explication": "; ".join(f"{LIB[k]} : {v}" for k, v in vs.items())})
    ouvertes = sum(r["situation"] == "indéterminée" for r in res)
    return Sortie({"croisements": res, "criteres": [c.model_dump() for c in e.criteres], "avertissement": "Remplir les critères n'établit ni l'acte ni l'intention."},
                  alertes=[f"{ouvertes} situation(s) restent ouvertes faute d'information : elles ne sont pas exclues."] if ouvertes else [])


class Variante(Entree):
    genre: Literal["acces_occasionnel", "partage_d_information", "autre_canal"] = Field(title="Variante")
    acte: str = Field(title="Acte")
    description: str = Field(min_length=5, title="Comment elle se serait produite")
    verification: str = Field(min_length=5, title="Ce qui la vérifierait")


class Varier(Entree):
    variantes: list[Variante] = Field(min_length=1, title="Variantes")


@operation("M11.5", Varier)
def varier(op: Op, e: Varier) -> Sortie:
    s2, s4 = op.section(2), op.section(4)
    actes = {a["id"] for a in s2["actes"]}
    if inc := [v.acte for v in e.variantes if v.acte not in actes]:
        raise Invalide(f"Acte inconnu : {inc[0]}.")
    combos, tronques = [], []
    for c in s4["criteres"]:
        ls = [m for m in s2["matrice"] if m["acte"] == c["acte"]]
        oui = {m["entite"]: {k for k in c["necessaires"] if m["cellules"][k]["valeur"] == "oui"} for m in ls}
        reparties, complet = minimales(oui, set(c["necessaires"]))
        combos += [{"acte": c["acte"], "entites": g, "constat": "critères documentés seulement si les rôles sont répartis"} for g in reparties if len(g) > 1]
        if not complet:
            tronques.append(c["acte"])
    vides = [c["acte"] for c in s4["criteres"] if not any(r["acte"] == c["acte"] and r["situation"] == "critères documentés" for r in s4["croisements"])]
    faits = {v.genre for v in e.variantes}
    man = {"acces_occasionnel", "partage_d_information", "autre_canal"} - faits
    return Sortie({"variantes": [v.model_dump() for v in e.variantes], "roles_repartis": combos, "intersections_vides": vides}, "partielle" if man else "realisee",
                  "Variantes non examinées : " + ", ".join(sorted(x.replace("_", " ") for x in man)) if man else "",
                  [f"Intersection vide pour « {a} » : les listes sont peut-être incomplètes." for a in vides]
                  + [f"« {a} » : trop de répartitions possibles, la liste est tronquée." for a in tronques])


@vues("M11")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "tableau", "titre": "Rôles", "colonnes": ["Entité", "Rôle", "Lien", "Période", "Passage"],
                    "lignes": [[{"ref": r["entite"]}, r["role"], r["avec"], f"{r['debut'] or '?'} à {r['fin'] or '?'}", {"ref": r["citation"]}] for r in s1["roles"]]})
    if s2 := art.sortie(2):
        for a in s2["actes"]:
            ls = [m for m in s2["matrice"] if m["acte"] == a["id"]]
            res.append({"type": "matrice", "titre": f"{a['libelle']}, du {a['debut']} au {a['fin']}", "lignes": [m["entite"] for m in ls], "colonnes": [LIB[c] for c in COLONNES],
                        "cellules": [[{"etat": m["cellules"][c]["valeur"], "texte": m["cellules"][c]["objection"] or m["cellules"][c]["valeur"], "refs": [m["cellules"][c]["appui"]] if m["cellules"][c]["appui"] else []} for c in COLONNES] for m in ls]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "Détails réputés privés", "colonnes": ["Détail", "Première diffusion", "Constat"], "lignes": [[d["detail"], d["premiere_diffusion"], d["constat"]] for d in s3["details"]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Croisement", "colonnes": ["Acte", "Entité", "Situation", "Détail"], "lignes": [[r["acte"], {"ref": r["entite"]}, r["situation"], r["explication"]] for r in s4["croisements"]]})
    return res
