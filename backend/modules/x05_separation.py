"""X05 • Choisir la prochaine pièce en fonction des scénarios qu'elle distingue, sans probabilité ni score."""
from __future__ import annotations


from pydantic import Field

from backend.analysis import separation
from backend.domain import pistes
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.m17_heures import calculer


class Copie(Entree):
    a: str = Field(title="Hypothèse", json_schema_extra={"widget": "ref:H"})
    b: str = Field(title="Copie de la même branche", json_schema_extra={"widget": "ref:H"})
    motif: str = Field(min_length=3, title="Pourquoi c'est la même branche")


class Scenarios(Entree):
    question: str = Field(min_length=5, title="Question commune")
    hypotheses: list[str] = Field(min_length=2, title="Scénarios", json_schema_extra={"widget": "ref:H"})
    copies: list[Copie] = Field(default=[], title="Copies déclarées")
    exclusifs: bool = Field(title="Ces scénarios s'excluent deux à deux")
    exhaustifs: bool = Field(title="Aucun autre scénario n'est envisageable")


def _plat(t) -> str:
    return " ".join(str(t or "").casefold().split()).rstrip(".")


@operation("X05.1", Scenarios)
def scenarios(op: Op, e: Scenarios) -> Sortie:
    hs = list(dict.fromkeys(e.hypotheses))
    vs = {h: op.objet(h, "H") for h in hs}
    copies = [(c.a, c.b) for c in e.copies]
    if inc := [x for c in copies for x in c if x not in vs]:
        raise Invalide(f"{inc[0]} n'est pas dans la liste.")
    # Même proposition mot pour mot, ou relation « identique » : c'est la même branche.
    for i, a in enumerate(hs):
        for b in hs[i + 1:]:
            if _plat(vs[a].donnees["proposition"]) == _plat(vs[b].donnees["proposition"]) or any(r["avec"] == y and r["relation"] == "identique" for x, y in ((a, b), (b, a)) for r in vs[x].donnees["relations"]):
                copies.append((a, b))
    chef = separation.fusionner(hs, copies)
    distincts = list(dict.fromkeys(chef.values()))
    if len(distincts) < 2:
        raise EnAttente("Il ne reste qu'un scénario distinct : il n'y a rien à départager.")
    # La relation peut n'être écrite que sur l'une des deux hypothèses, ou sur une copie fusionnée.
    liees = {}
    for a in hs:
        for r in vs[a].donnees["relations"]:
            x, y = chef[a], chef.get(r["avec"])
            if y and x != y and r["relation"] in ("incluse", "contient", "recouvrement", "compatible"):
                liees.setdefault(frozenset((x, y)), [x, y, r["relation"]])
    chevauchent = list(liees.values())
    disjoints = e.exclusifs and not chevauchent
    return Sortie({"question": e.question, "distincts": distincts, "fusions": {h: c for h, c in chef.items() if h != c}, "chevauchements": chevauchent, "exclusifs": disjoints, "exhaustifs": e.exhaustifs,
                   "classement_possible": disjoints and e.exhaustifs}, alertes=([f"{', '.join(k for k in chef if k != chef[k])} : copies fusionnées, elles ne pèsent pas deux fois."] if len(distincts) < len(hs) else [])
                  + ([] if disjoints and e.exhaustifs else ["Scénarios qui se chevauchent ou liste ouverte : comparaison par paires seulement."]), titre=f"Prochaine pièce : {e.question}"[:200])


class Issue(Entree):
    nom: str = Field(min_length=2, title="Issue")
    restent: list[str] = Field(min_length=1, title="Scénarios encore compatibles", json_schema_extra={"widget": "ref:H"})


class TestIssues(Entree):
    __test__ = False
    test: str = Field(title="Test", json_schema_extra={"widget": "ref:T"})
    issues: list[Issue] = Field(min_length=2, title="Issues interprétables")
    si_inexploitable: str = Field(min_length=3, title="Conséquence si le résultat est inexploitable")
    risque_inexploitable: str = Field(min_length=3, title="Ce qui pourrait le rendre inexploitable")
    autorise: bool = Field(title="Accès autorisé ou à demander par la voie prévue")
    document: str = Field(min_length=3, title="Document visé")
    depositaire: str | None = Field(None, title="Dépositaire")
    delai: str | None = Field(None, title="Délai connu")
    cout: str | None = Field(None, title="Coût connu")
    risques: str | None = Field(None, title="Risques")
    urgence_conservation: str | None = Field(None, title="Urgence de conservation")


class Issues(Entree):
    tests: list[TestIssues] = Field(min_length=1, title="Tests")


@operation("X05.2", Issues)
def issues(op: Op, e: Issues) -> Sortie:
    s1 = op.section(1)
    alias = {**{h: h for h in s1["distincts"]}, **s1["fusions"]}
    if len({t.test for t in e.tests}) != len(e.tests):
        raise Invalide("Un test est décrit deux fois.")
    res = []
    for t in e.tests:
        op.objet(t.test, "T")
        d = t.model_dump()
        for i in d["issues"]:
            if inc := [h for h in i["restent"] if h not in alias]:
                raise Invalide(f"{t.test} : {inc[0]} n'est pas un scénario de cette comparaison.")
            i["restent"] = list(dict.fromkeys(alias[h] for h in i["restent"]))
        res.append(d)
    calculer(separation.evaluer, [{"id": d["test"], "issues": d["issues"]} for d in res], s1["distincts"])
    return Sortie({"tests": res}, alertes=[f"{d['test']} : accès non autorisé, exclu des recommandations." for d in res if not d["autorise"]])


class Comparer(Entree):
    pass


def _meilleurs(mesures: list[dict], autorises: set[str]) -> list[str]:
    """Plus petit pire cas parmi les tests autorisés qui séparent. Un test interdit ne prend la place de personne."""
    utiles = [x for x in mesures if x["id"] in autorises and x["separe"]]
    return [x["id"] for x in utiles if x["pire_cas"] == min(y["pire_cas"] for y in utiles)]


@operation("X05.3", Comparer)
def comparer(op: Op, e: Comparer) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    ts = [{"id": t["test"], "issues": t["issues"]} for t in s2["tests"]]
    r = calculer(separation.evaluer, ts, s1["distincts"])
    code = op.calcul("separation", separation.VERSION, {"scenarios": s1["distincts"], "tests": ts}, {"tests": r}, "Scénarios restants par test")
    if s1["classement_possible"]:
        meilleurs = _meilleurs(r, {t["test"] for t in s2["tests"] if t["autorise"]})
        return Sortie({"calcul": code, "mode": "pire cas interprétable", "tests": r, "separent_le_plus": meilleurs, "sans_effet": [x["id"] for x in r if not x["separe"]], "avertissement": "Nombre de scénarios restants, pas une probabilité."})
    return Sortie({"calcul": code, "mode": "par paires", "tests": [{k: x[k] for k in ("id", "paires_separees", "si_inexploitable")} for x in r], "separent_le_plus": [], "sans_effet": [x["id"] for x in r if not x["paires_separees"]],
                   "avertissement": "Scénarios chevauchants ou liste ouverte : aucun classement numérique."})


class Recommander(Entree):
    conditions_comparables: bool = Field(title="Accès, délai et qualité comparables entre les tests")
    explication_ordinaire: str = Field(default="Aucun de ces scénarios : une cause ordinaire non listée reste possible.", min_length=5, title="Explication ordinaire à garder ouverte")
    decision: str | None = Field(None, title="Décision à réexaminer")


@operation("X05.4", Recommander)
def recommander(op: Op, e: Recommander) -> Sortie:
    s1, s2, s3 = op.section(1), op.section(2), op.section(3)
    ok = {t["test"]: t for t in s2["tests"] if t["autorise"]}
    urg = [{"test": t["test"], "document": t["document"], "urgence": t["urgence_conservation"], "par": "responsable habilité"} for t in ok.values() if t["urgence_conservation"]]
    choix = _meilleurs(s3["tests"], set(ok)) if s1["classement_possible"] else []
    if not ok:
        sans_choix = "Aucun de ces tests n'est autorisé : aucune recommandation."
    elif s1["classement_possible"]:
        sans_choix = "Aucun test autorisé ne départage ces scénarios."
    elif separants := [x["id"] for x in s3["tests"] if x["id"] in ok and x["paires_separees"]]:
        sans_choix = f"Comparaison par paires : aucun classement, donc aucune recommandation. {', '.join(separants)} distingue{'nt' if len(separants) > 1 else ''} pourtant certaines paires."
    else:
        sans_choix = "Comparaison par paires : aucun test autorisé ne distingue deux de ces scénarios."
    strat = [s for s in calculer(separation.strategies, [{"id": t["test"], "issues": t["issues"]} for t in ok.values() if t["test"] not in s3["sans_effet"]], s1["distincts"])] if s1["classement_possible"] and len(ok) > 1 else []
    seul = min((x["pire_cas"] for x in s3["tests"] if x["id"] in ok), default=None) if s1["classement_possible"] else None
    # Utile si elle réduit le pire cas, ou si la seconde étape ne sert que dans certaines issues du test recommandé.
    utile = next((s for s in strat if s["pire_cas"] < seul), None) or next((s for s in strat if s["d_abord"] in choix and any(b["puis"] for b in s["branches"])), None)
    ps = []
    for t in choix[:3]:
        d = ok[t]
        det = " ; ".join(f"{i['nom']} : restent {', '.join(i['restent'])}" for i in d["issues"])
        p = pistes.proposer(op, question=f"{s1['question'].rstrip(' ?')} : que dit {d['document']} ?", premisses=[t], documente=[f"Issues écrites d'avance pour {t} : {det}"], inconnu=["L'issue réelle du test."], actes=[s1["question"]], hypotheses=s1["distincts"], decision_anterieure=e.decision,
                            action={"genre": "demander", "libelle": f"Réaliser {t}", "document": d["document"], "depositaire": d["depositaire"], "point": s1["question"], "cout": d["cout"], "delai": d["delai"]}, urgence_conservation=d["urgence_conservation"],
                            consequences={"favorable": f"Restent {', '.join(d['issues'][0]['restent'])}.", "defavorable": f"Restent {', '.join(d['issues'][1]['restent'])}.", "inexploitable": f"Les {len(s1['distincts'])} scénarios restent ouverts. {d['si_inexploitable']}", "reste_indetermine": "Ce qui distingue les scénarios qui restent ensemble."},
                            explication_ordinaire=e.explication_ordinaire, affaiblirait=f"Un résultat inexploitable : {d['risque_inexploitable']}.", motif=f"pire cas : {seul} scénario(s) restant(s)", parametres={"test": t})
        ps.append({"test": t, "piste": p["code"]})
    reserve = "" if e.conditions_comparables or not choix else "Accès, délai ou qualité diffèrent : la séparation seule ne suffit pas à choisir."
    return Sortie({"recommandes": choix, "ex_aequo": len(choix) > 1, "pistes": ps, "strategie": utile, "conserver_d_abord": urg, "risque_d_echec": {t: ok[t]["risque_inexploitable"] for t in choix},
                   "aucune_recommandation": not choix}, "partielle" if reserve else "realisee", reserve,
                  [f"Préserver {u['document']} : {u['urgence']}. À faire par le {u['par']}, quel que soit l'ordre des tests." for u in urg] + ([] if choix else [sans_choix]))


@vues("X05")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if (s1 := art.sortie(1)) and (s2 := art.sortie(2)):
        for t in s2["tests"]:
            res.append({"type": "matrice", "titre": f"{t['test']} : {t['document']}", "lignes": [*(i["nom"] for i in t["issues"]), "Inexploitable"], "colonnes": s1["distincts"],
                        "cellules": [*([{"etat": "reste", "texte": "reste possible"} if h in i["restent"] else {"etat": "ecarte", "texte": "écarté si cette issue"} for h in s1["distincts"]] for i in t["issues"]), [{"etat": "reste", "texte": "reste possible"} for _ in s1["distincts"]]]})
    if s3 := art.sortie(3):
        if s3["mode"] == "par paires":
            res.append({"type": "tableau", "titre": "Paires distinguées", "colonnes": ["Test", "Paires"], "lignes": [[{"ref": x["id"]}, "; ".join(" et ".join(p) for p in x["paires_separees"]) or "aucune"] for x in s3["tests"]]})
        else:
            res.append({"type": "tableau", "titre": "Scénarios restants", "colonnes": ["Test", "Pire cas interprétable", "Meilleur cas", "Si inexploitable"], "lignes": [[{"ref": x["id"]}, x["pire_cas"], x["meilleur_cas"], x["si_inexploitable"]] for x in s3["tests"]]})
    if s4 := art.sortie(4):
        if s := s4["strategie"]:
            res.append({"type": "tableau", "titre": f"Stratégie : {s['d_abord']}, puis {s['ensuite']} si besoin", "colonnes": ["Issue du premier test", "Restent", "Ensuite"], "lignes": [[b["issue"], ", ".join(b["restent"]), b["puis"] or "s'arrêter"] for b in s["branches"]]})
        if s4["conserver_d_abord"]:
            res.append({"type": "liste", "titre": "À préserver, séparément", "elements": [f"{u['document']} : {u['urgence']}" for u in s4["conserver_d_abord"]]})
    return res
