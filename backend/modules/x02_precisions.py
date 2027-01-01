"""X02 • Repérer les affirmations devenues plus précises que leur source, sans mettre personne en cause."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.analysis import precisions
from backend.analysis.exact import exact, rendre
from backend.analysis.temps import secondes_entre
from backend.domain import pistes
from backend.domain.erreurs import EnAttente, Invalide
from backend.domain.objets import Polarite
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import calculer
from backend.storage import depot
from backend.storage.models import Objet

C = {"widget": "citation"}


class Maillon(Entree):
    id: str = Field(pattern=r"^[a-z0-9_]{1,30}$", title="Identifiant court")
    citation: str = Field(title="Passage", json_schema_extra=C)
    assertion: str | None = Field(None, title="Assertion correspondante", json_schema_extra={"widget": "ref:A"})
    reprend: list[str] = Field(default=[], title="Reprend", description="Identifiants des maillons dont il s'inspire. Vide : formulation première retrouvée")
    sujet: str | None = Field(None, title="Sujet, tel qu'écrit")
    objet: str | None = Field(None, title="Objet")
    verbe: str | None = Field(None, title="Action")
    localisation: str | None = Field(None, title="Lieu")
    debut: str | None = Field(None, title="Heure ou début", description="Date et heure ISO")
    fin: str | None = Field(None, title="Fin", description="Vide pour un instant")
    duree_affirmee: bool = Field(default=False, title="Affirme toute la durée", description="Oui pour « de 20 h à 22 h », non pour « entre 20 h et 22 h »")
    marge: bool = Field(default=False, title="Heure approximative")
    polarite: Polarite = Field("affirmative", title="Polarité")
    mode: Literal["direct", "rapporte"] = Field(title="Observation directe ou propos rapporté")
    certitude: Literal["inconnue", "possible", "probable", "certain"] = Field("inconnue", title="Degré de certitude exprimé")


class Chaine(Entree):
    decisive: str = Field(title="Maillon de l'affirmation décisive")
    maillons: list[Maillon] = Field(min_length=2, title="Chaîne de reprises")


def _ancetres(ms: dict[str, dict], i: str) -> set[str]:
    res, pile = set(), list(ms[i]["reprend"])
    while pile:
        x = pile.pop()
        if x not in res:
            res.add(x)
            pile += ms[x]["reprend"]
    return res


@operation("X02.1", Chaine)
def chaine(op: Op, e: Chaine) -> Sortie:
    ids = {m.id for m in e.maillons}
    if len(ids) != len(e.maillons) or e.decisive not in ids:
        raise Invalide("Identifiants de maillons répétés, ou maillon décisif absent de la chaîne.")
    origine = next((m.debut for m in e.maillons if m.debut), None)
    res = {}
    for m in e.maillons:
        if inc := [x for x in m.reprend if x not in ids or x == m.id]:
            raise Invalide(f"{m.id} reprend un maillon inconnu : {inc[0]}.")
        d = {**m.model_dump(), "citation": op.citer(m.citation)}
        d["texte"] = d["citation"]["texte"]
        for k in ("sujet", "objet", "verbe", "localisation"):
            if d[k] and not re.search(rf"(?<!\w){re.escape(d[k])}(?!\w)", d["texte"], re.I):
                raise Invalide(f"{m.id} : « {d[k]} » ne figure pas dans le passage. Recopiez ses mots.")
        if m.assertion:
            op.objet(m.assertion, "A")
        if m.fin and not m.debut:
            raise Invalide(f"{m.id} : une fin sans début.")
        d["min_s"] = str(rendre(calculer(secondes_entre, origine, m.debut))) if m.debut else None
        d["max_s"] = str(rendre(calculer(secondes_entre, origine, m.fin or m.debut))) if m.debut else None
        if m.debut and exact(d["max_s"]) < exact(d["min_s"]):
            raise Invalide(f"{m.id} : intervalle inversé.")
        res[m.id] = d
    for i in ids:
        if i in _ancetres(res, i):
            raise Invalide(f"Reprise circulaire autour de {i} : aucune formulation première n'est identifiable.")
    premiers = [i for i, m in res.items() if not m["reprend"]]
    return Sortie({"decisive": e.decisive, "maillons": list(res.values()), "premiers": premiers, "origine": origine, "derives": {i: sorted(_ancetres(res, i)) for i in res}},
                  alertes=[f"{i} ne reprend rien : formulation la plus ancienne retrouvée, peut-être pas la première." for i in premiers], titre=f"Précision de « {res[e.decisive]['texte'][:120]} »")


class Comparer(Entree):
    pass


@operation("X02.2", Comparer)
def comparer(op: Op, e: Comparer) -> Sortie:
    s1 = op.section(1)
    ms = {m["id"]: m for m in s1["maillons"]}
    ordre = sorted(ms, key=lambda i: (len(_ancetres(ms, i)), list(ms).index(i)))
    res, introduites = [], {}
    for i in ordre:
        for p in ms[i]["reprend"]:
            for d in precisions.comparer(ms[p], ms[i]):
                # Ce qu'un autre parent disait déjà n'est pas ajouté par ce maillon.
                if d["sens"] == "ajout" and any(d["champ"] not in {x["champ"] for x in precisions.comparer(ms[q], ms[i]) if x["sens"] == "ajout"} for q in ms[i]["reprend"] if q != p):
                    continue
                if (i, d["champ"], d["sens"]) in {(r["introduit_par"], r["champ"], r["sens"]) for r in res}:
                    continue
                r = {**d, "depuis": p, "introduit_par": i, "citation_avant": ms[p]["citation"]["ref"], "citation_apres": ms[i]["citation"]["ref"]}
                res.append(r)
                if d["sens"] != "attenuation":
                    introduites.setdefault((d["champ"], d["question"]), i)
    code = op.calcul("precisions", precisions.VERSION, {"maillons": [{k: m[k] for k in ("id", "texte", "min_s", "max_s", "certitude", "mode", "polarite", "reprend")} for m in ms.values()]}, {"differences": res}, "Différences de formulation")
    amont = _ancetres(ms, s1["decisive"]) | {s1["decisive"]}
    utiles = [r for r in res if r["introduit_par"] in amont]
    return Sortie({"calcul": code, "differences": res, "precisions": [r for r in utiles if r["sens"] != "attenuation"], "reserves_perdues": [r for r in utiles if r["sens"] == "attenuation"],
                   "repetitions": [i for i in ms if ms[i]["reprend"] and i not in {r["introduit_par"] for r in res}]},
                  alertes=["Une synthèse raccourcie n'est pas, à elle seule, une erreur."] if res else ["Aucune précision ajoutée le long de cette chaîne."])


class Appui(Entree):
    champ: Literal["sujet", "objet", "verbe", "heure", "intervalle", "polarite", "mode", "localisation", "certitude"] = Field(title="Précision à justifier")
    maillon: str | None = Field(None, title="Maillon qui ajoute la précision", description="Nécessaire si la même précision a été ajoutée à plusieurs endroits de la chaîne")
    citation: str = Field(title="Passage de la pièce indépendante", json_schema_extra=C)
    famille: str | None = Field(None, title="Famille d'origine", json_schema_extra={"widget": "ref:G"})
    documente: str = Field(min_length=5, title="Ce que ce passage documente exactement")
    ne_documente_pas: str = Field(min_length=5, title="Ce qu'il ne documente pas")
    debut: str | None = Field(None, title="Instant ou début documenté")
    fin: str | None = Field(None, title="Fin documentée")
    repond: bool = Field(title="Ce passage répond entièrement à la question posée")


class Appuyer(Entree):
    appuis: list[Appui] = Field(default=[], title="Pièces indépendantes")
    recherche: list[str] = Field(default=[], title="Recherches faites, même sans résultat")


def _repere(ref: str) -> tuple[str, set[str]]:
    """Pièce et repères d'une référence, sans révision ni sélection. « S001@1:L02-L03 » touche L02 et L03."""
    s, _, r = pistes.sans_revision(ref).partition(":")
    return s, ({r, *r.split("-")} if r else set())


def _se_touchent(a: str, b: str) -> bool:
    (s, x), (t, y) = _repere(a), _repere(b)
    return s == t and (not x or not y or bool(x & y))


def _rattache(op: Op, famille: dict, ref: str) -> bool:
    """Le passage figure-t-il dans cette famille, directement, par sa pièce ou par une assertion qui le cite ?"""
    for m in [famille["origine"], *famille["membres"]]:
        if re.match(r"S\d+", m):
            if _se_touchent(m, ref):
                return True
        elif re.fullmatch(r"A\d+", m) and _se_touchent(op.objet(m, "A", nature="famille").donnees["citation"], ref):
            return True
    return False


@operation("X02.3", Appuyer)
def appuyer(op: Op, e: Appuyer) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    if not e.appuis and not e.recherche and s2["precisions"]:
        raise EnAttente("Cherchez une pièce indépendante et consignez la recherche, même sans résultat.")
    ms = {m["id"]: m for m in s1["maillons"]}
    dans = {m["citation"]["ref"].split("@")[0] for m in ms.values()}
    familles = {op.objet(m["assertion"], "A").donnees.get("famille") for m in ms.values() if m["assertion"]} - {None}
    demandes: dict[str, list[str]] = {}
    for p in s2["precisions"]:
        if p["introduit_par"] not in demandes.setdefault(p["champ"], []):
            demandes[p["champ"]].append(p["introduit_par"])
    res, alertes = [], []
    for a in e.appuis:
        ou = demandes.get(a.champ, [])
        if not ou or a.maillon and a.maillon not in ou:
            raise Invalide(f"Aucune précision ajoutée sur « {a.champ} »{f' par {a.maillon}' if a.maillon else ''} : cet appui ne répond à rien.")
        if len(ou) > 1 and not a.maillon:
            raise Invalide(f"« {a.champ} » a été précisé par {' et '.join(ou)} : indiquez le maillon auquel cet appui répond.")
        vise = a.maillon or ou[0]
        c = op.citer(a.citation)
        if c["ref"].split("@")[0] in dans:
            raise Invalide(f"{c['ref']} appartient à la chaîne de reprises : une reprise ne corrobore pas ce qu'elle répète.")
        liens = {k: n for k, n in pistes.apparentees(op.ctx, c["ref"].split("@")[0]).items() if k in dans}
        if v := next((k for k, n in liens.items() if n == "version"), None):
            raise Invalide(f"{c['ref']} est une autre version de {v}, qui appartient à la chaîne : une copie ne corrobore pas ce qu'elle répète.")
        reserve = None
        if a.famille:
            g = op.objet(a.famille, "G", nature="famille").donnees
            if a.famille in familles or any(_rattache(op, g, m["citation"]["ref"]) for m in ms.values()):
                raise Invalide(f"{c['ref']} relève de la même origine {a.famille} que la chaîne.")
            if not _rattache(op, g, c["ref"]):
                reserve = f"indépendance non établie : {a.famille} ne contient pas ce passage"
            elif liens:
                reserve = f"indépendance non établie : pièce tirée du même ensemble que {', '.join(sorted(liens))}"
        else:
            reserve = "indépendance non établie (voir M08)"
        m = ms[vise]
        couv = None
        if a.debut:
            b = {"min_s": rendre(calculer(secondes_entre, s1["origine"] or a.debut, a.debut)), "max_s": rendre(calculer(secondes_entre, s1["origine"] or a.debut, a.fin or a.debut))}
            couv = precisions.couvre(b, m)
            couv["reste_s"] = None if couv["reste_s"] is None else rendre(couv["reste_s"])
        if a.repond and a.champ in ("heure", "intervalle") and (couv is None or couv["etat"] != "entier"):
            raise Invalide("Ce passage ne couvre pas tout l'intervalle affirmé : il ne peut pas répondre entièrement à la question de durée.")
        res.append({**a.model_dump(), "citation": c, "couverture": couv, "maillon": vise, "independante": reserve is None, "independance": reserve or "origine distincte"})
        if reserve:
            alertes.append(f"{c['ref']} : {reserve}.")
    vise_par = lambda p: [r for r in res if (r["champ"], r["maillon"]) == (p["champ"], p["introduit_par"])]  # noqa: E731
    reste = [{"champ": p["champ"], "question": p["question"], "introduit_par": p["introduit_par"], "reponses_partielles": [r["citation"]["ref"] for r in vise_par(p) if not r["repond"]]}
             for p in s2["precisions"] if not any(r["repond"] and r["independante"] for r in vise_par(p))]
    return Sortie({"appuis": res, "recherche": e.recherche, "sans_support": reste}, alertes=alertes)


class Dependre(Entree):
    explication_ordinaire: str = Field(default="Synthèse raccourcie, ou précision tirée d'une pièce non versée au dossier.", min_length=5, title="Meilleure explication ordinaire")
    decision: str | None = Field(None, title="Décision à réexaminer", description="Code du registre, si elle est connue")
    hypotheses: list[str] = Field(default=[], title="Hypothèses concernées", json_schema_extra={"widget": "ref:H"})


@operation("X02.4", Dependre)
def dependre(op: Op, e: Dependre) -> Sortie:
    s1, s2, s3 = op.section(1), op.section(2), op.section(3)
    ctx, ms = op.ctx, {m["id"]: m for m in s1["maillons"]}
    dec = ms[s1["decisive"]]
    touches = []
    if dec["assertion"]:
        masques = depot.objets_masques(ctx)
        for oid in depot.descendants(ctx, objet_id=op.objet(dec["assertion"]).objet.id):
            o = ctx.db.get(Objet, oid)
            if o.code != op.art.code and o.id not in masques and o.categorie not in ("J", pistes.CATEGORIE, "CALC"):
                touches.append({"code": o.code, "categorie": o.categorie, "titre": o.titre, "proposition": "réexaminer dans une variante (M42.2), sans la précision"})
    res, ouvertes = [], set()
    for r in s3["sans_support"]:
        p = next(x for x in s2["precisions"] if (x["champ"], x["introduit_par"], x["question"]) == (r["champ"], r["introduit_par"], r["question"]))
        a, b = ms[p["depuis"]], ms[p["introduit_par"]]
        partiels = [x for x in s3["appuis"] if (x["champ"], x["maillon"]) == (r["champ"], r["introduit_par"])]
        x = pistes.proposer(op, question=r["question"], premisses=[a["citation"]["ref"], b["citation"]["ref"], *(y["citation"]["ref"] for y in partiels)],
                            documente=[f"Source : « {a['texte']} »", *(f"{y['citation']['ref']} : {y['documente']}" for y in partiels)], deduit=[f"Reprise : « {b['texte']} »"],
                            inconnu=[f"Aucun support indépendant retrouvé pour ce que la reprise ajoute ({r['champ']}).", *(y["ne_documente_pas"] for y in partiels)], actes=[f"{r['champ']} : {dec['texte'][:120]}"],
                            decision_anterieure=e.decision, hypotheses=e.hypotheses, decharge="La précision ajoutée n'est pas établie : elle ne peut être retenue contre personne.",
                            action={"genre": "relire", "libelle": f"Relire {b['citation']['ref']} et la pièce qu'il citait", "document": b["citation"]["ref"].split("@")[0], "depositaire": None, "point": f"{r['champ']} : {r['question']}", "cout": "nul", "delai": None},
                            consequences={"favorable": "La précision reçoit un support et l'affirmation est conservée avec sa référence.", "defavorable": "L'affirmation revient à la formulation de sa source et ce qui en dépend est réexaminé.",
                                          "inexploitable": "L'affirmation reste marquée sans support.", "reste_indetermine": "Ce que la source ne dit pas."},
                            explication_ordinaire=e.explication_ordinaire, affaiblirait=f"Une pièce indépendante qui documente {r['champ']} dans les mêmes termes.", motif=f"précision ajoutée sur {r['champ']} par {b['citation']['ref']}", parametres={"champ": r["champ"], "passage": b["citation"]["ref"]},
                            perimetre=pistes.sans_revision(b["citation"]["ref"]))
        ouvertes.add(x["code"])
        res.append({"champ": r["champ"], "piste": x["code"]})
    for y in s3["appuis"]:
        if not (y["repond"] and y["independante"]):
            continue
        passage = ms[y["maillon"]]["citation"]["ref"]
        for v in pistes.du_fil(ctx, op.art.code, "X02.4", champ=y["champ"]):
            # Une piste d'avant l'enregistrement du passage se reconnaît à ses prémisses.
            if v.code not in ouvertes and passage in {p["ref"] for p in v.donnees["premisses"]}:
                pistes.combler(op, v.code, [y["citation"]["ref"]], f"X02 : support trouvé pour {y['champ']}, à revoir")
                if v.code not in {x["piste"] for x in res}:
                    res.append({"champ": y["champ"], "piste": v.code})
    return Sortie({"decisions_dependantes": touches, "pistes": res, "portee": "Cette lacune ne désigne personne."},
                  alertes=[f"{s['champ']} : réserve disparue entre {s['depuis']} et {s['introduit_par']}." for s in s2["reserves_perdues"]])


@vues("X02")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s1 := art.sortie(1):
        res.append({"type": "graphe", "titre": "Chaîne de reprises", "noeuds": [{"id": m["id"], "libelle": m["texte"][:90], "type": "decisive" if m["id"] == s1["decisive"] else "maillon", "ref": m["citation"]["ref"]} for m in s1["maillons"]],
                    "aretes": [{"de": p, "vers": m["id"], "libelle": "repris par", "type": "derive"} for m in s1["maillons"] for p in m["reprend"]]})
    if s2 := art.sortie(2):
        f = lambda v: None if v is None else " à ".join(v) if isinstance(v, list) else v  # noqa: E731
        res.append({"type": "tableau", "titre": "Ce qui change d'une formulation à l'autre", "colonnes": ["Champ", "Avant", "Après", "Nature", "Premier passage", "Question"],
                    "lignes": [[d["champ"], f(d["avant"]), f(d["apres"]), {"etat": d["sens"], "texte": {"ajout": "précision ajoutée", "attenuation": "réserve disparue", "changement": "changement"}[d["sens"]]}, {"ref": d["citation_apres"]}, d["question"]] for d in s2["differences"]]})
    if s3 := art.sortie(3):
        res.append({"type": "tableau", "titre": "Appuis indépendants", "colonnes": ["Champ", "Passage", "Documente", "Ne documente pas"], "lignes": [[a["champ"], {"ref": a["citation"]["ref"]}, a["documente"], a["ne_documente_pas"]] for a in s3["appuis"]]})
    if s4 := art.sortie(4):
        res.append({"type": "tableau", "titre": "Décisions dépendantes", "colonnes": ["Élément", "Titre", "Proposition"], "lignes": [[{"ref": t["code"]}, t["titre"], t["proposition"]] for t in s4["decisions_dependantes"]]})
    return res
