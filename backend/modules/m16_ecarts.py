"""M16 • Qualifier chaque écart. Crée et révise la fiche D : deux énoncés confrontés, jamais deux personnes départagées."""
from __future__ import annotations

import re
from typing import Literal

from pydantic import Field

from backend.documents import recits
from backend.documents.partage import citer, enrichir, lignes, piece, sans_jugement
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage.depot import Dep

CRITERES = {"entite": ("même personne ou entité", "sujet"), "objet": ("même objet", "objet"), "etat": ("même état ou même action", "action"), "instant": ("même instant", "temps"),
            "unites": ("mêmes unités", None), "sens": ("mêmes sens des termes", None)}
_PERCEPTION = re.compile(r"(?:\bn['’]\s*|\bne\s+(?:l['’]|les?\s|la\s)?)\s*(?:l['’])?(?:ai|a|as|avons|avez|ont|avait|avais|aurais)?\s*(?:pas|rien|jamais|plus|aucune?)?\s*(?:pu\s+|su\s+)?"
                         r"(?:vu|voir|aper[çc]u|entendu|entendre|remarqu[ée]|reconnu|not[ée]|distingu[ée]|vois|voyais|entends|entendais)\b", re.I)
_DESIGNE = re.compile(r"\b(est faux|est fausse|a tort|se trompe|s['’]est tromp[ée]+|dit vrai|a raison|est erron[ée]+|est exacte?)\b", re.I)


class Critere(Entree):
    critere: Literal["entite", "objet", "etat", "instant", "unites", "sens"] = Field(title="Critère")
    verdict: Literal["oui", "non", "inconnu"] = Field(title="Identique dans les deux énoncés ?")
    motif: str | None = Field(None, title="Ce qui l'établit")


class Aligner(Entree):
    a1: str = Field(title="Premier énoncé", json_schema_extra={"widget": "ref:A"})
    a2: str = Field(title="Second énoncé", json_schema_extra={"widget": "ref:A"})
    criteres: list[Critere] = Field(default=[], title="Comparabilité", description="À confirmer un par un. Un critère non renseigné reste inconnu.")


def _indice(champ: str | None, x: dict, y: dict) -> str:
    """Ce que disent les attributs déjà codés : concordants, differents ou muets."""
    if champ is None or not x.get(champ) or not y.get(champ):
        return "muet"
    h1, h2 = recits.heures(x[champ]), recits.heures(y[champ])
    if h1 and h2:
        return "concordant" if [h["secondes"] for h in h1] == [h["secondes"] for h in h2] else "different"
    return "concordant" if recits.porte(x[champ], y[champ]) and recits.porte(y[champ], x[champ]) else "different"


@operation("M16.1", Aligner)
def aligner(op: Op, e: Aligner) -> Sortie:
    if e.a1 == e.a2:
        raise Invalide("Un énoncé ne se confronte pas à lui-même.")
    vs, alertes, cotes = [op.objet(c, "A", nature="contradiction") for c in (e.a1, e.a2)], [], []
    for v in vs:
        if v.donnees["nature"] == "question":
            raise Invalide(f"{v.code} est le contenu d'une question. Seules des réponses ou des constats se confrontent.")
        c, al = citer(op, v.donnees["citation"], v.donnees["extrait"], nature="contradiction")
        alertes += al
        perception = _PERCEPTION.search(v.donnees["extrait"]) or _PERCEPTION.search(v.donnees["enonce"])
        cotes.append({"code": v.code, "enonce": v.donnees["enonce"], "ref": c["ref"], "extrait": v.donnees["extrait"], "polarite": v.donnees["polarite"], "certitude": v.donnees["certitude"], "nature": v.donnees["nature"],
                      "locuteur": v.donnees["locuteur"], "famille": v.donnees["famille"], "temps": v.donnees["temps"], "perception_negative": perception.group().strip() if perception else None})
    donnes = {c.critere: c for c in e.criteres}
    if len(donnes) != len(e.criteres):
        raise Invalide("Un critère est donné deux fois.")
    res = []
    for k, (libelle, champ) in CRITERES.items():
        ind, c = _indice(champ, vs[0].donnees, vs[1].donnees), donnes.get(k)
        if c and c.verdict == "oui" and ind == "different" and not c.motif:
            raise Invalide(f"{libelle.capitalize()} : les assertions portent « {vs[0].donnees[champ]} » et « {vs[1].donnees[champ]} ». Dites ce qui établit qu'il s'agit du même.", critere=k)
        res.append({"critere": k, "libelle": libelle, "verdict": c.verdict if c else "inconnu", "motif": c.motif if c else None, "indice": ind, "valeurs": [v.donnees.get(champ) if champ else None for v in vs]})
    inconnus = [x["libelle"] for x in res if x["verdict"] == "inconnu"]
    if cotes[0]["famille"] and cotes[0]["famille"] == cotes[1]["famille"]:
        alertes.append(f"Les deux énoncés ont la même origine ({cotes[0]['famille']}) : l'écart peut venir d'une retransmission.")
    return Sortie({"cotes": cotes, "criteres": res}, "partielle" if inconnus else "realisee", f"À confirmer : {', '.join(inconnus)}." if inconnus else "", alertes, titre=f"Écart entre {e.a1} et {e.a2}")


Categorie = Literal["contradiction_stricte", "divergence", "omission", "ambiguite", "apparence_resolue", "non_comparable"]


def proposer(s1: dict) -> dict:
    """Catégories admises et catégorie proposée, d'après les critères confirmés. La décision reste humaine."""
    a, b = s1["cotes"]
    verdicts = {c["critere"]: c["verdict"] for c in s1["criteres"]}
    non = [c["libelle"] for c in s1["criteres"] if c["verdict"] == "non"]
    inconnus = [c["libelle"] for c in s1["criteres"] if c["verdict"] == "inconnu"]
    percu = [x["code"] for x in (a, b) if x["perception_negative"]]
    opposes = {a["polarite"], b["polarite"]} == {"affirmative", "negative"}
    obstacles = []
    if non:
        obstacles.append("critères différents : " + ", ".join(non))
    if inconnus:
        obstacles.append("critères inconnus : " + ", ".join(inconnus))
    if percu:
        obstacles.append(f"{' et '.join(percu)} dit ne pas avoir perçu : ne pas percevoir un fait ne le nie pas")
    if "indeterminee" in (a["polarite"], b["polarite"]):
        obstacles.append("un des énoncés n'affirme ni ne nie")
    if any(x["certitude"] in ("incertaine", "ne_sait_plus", "approximative") for x in (a, b)):
        obstacles.append("un des énoncés est approximatif ou incertain")
    # L'instant ou l'entité qui diffèrent rendent les énoncés incomparables ; une formulation différente peut seulement diverger.
    if any(verdicts[k] == "non" for k in ("entite", "objet", "instant")):
        p = "non_comparable"
    elif percu or (not inconnus and not opposes and obstacles):
        p = "divergence"
    elif inconnus or "indeterminee" in (a["polarite"], b["polarite"]):
        p = "ambiguite"
    else:
        p = "divergence" if obstacles else "contradiction_stricte"
    return {"proposee": p, "stricte_possible": not obstacles, "obstacles": obstacles, "polarites_opposees": opposes}


class Classer(Entree):
    categorie: Categorie = Field(title="Catégorie")
    motif: str = Field(min_length=10, title="Pourquoi les deux énoncés peuvent, ou non, coexister")
    autre_explication: str = Field(min_length=5, title="Autre explication", description="Ce qui rendrait l'écart seulement apparent")


@operation("M16.2", Classer, rejouable=False)
def classer(op: Op, e: Classer) -> Sortie:
    sans_jugement(e.motif, e.autre_explication)
    s1 = op.section(1)
    p = proposer(s1)
    if e.categorie == "contradiction_stricte" and not p["stricte_possible"]:
        raise Invalide("Contradiction stricte refusée : " + " ; ".join(p["obstacles"]) + ".", proposee=p["proposee"])
    if e.categorie == "apparence_resolue" and not any(c["verdict"] == "non" or c["motif"] for c in s1["criteres"]):
        raise Invalide("Une apparence résolue s'appuie sur un critère différent ou motivé. Renseignez en M16.1 ce qui lève l'écart.")
    a1, a2 = (c["code"] for c in s1["cotes"])
    contenu = {"a1": a1, "a2": a2, "categorie": e.categorie, "motif": e.motif, "autre_explication": e.autre_explication, "test": None, "statut": "resolu" if e.categorie == "apparence_resolue" else "ouvert"}
    deja = op.art.sortie(2)
    if deja:
        d = op.objet(deja["ecart"], "D")
        if {d.donnees["a1"], d.donnees["a2"]} != {a1, a2}:
            raise Invalide(f"{d.code} oppose {d.donnees['a1']} et {d.donnees['a2']}. Ouvrez une nouvelle fiche pour une autre paire.")
        enrichir(op, d, {**d.donnees, **{k: contenu[k] for k in ("categorie", "motif", "autre_explication", "statut")}}, motif=f"reclassement : {e.categorie}")
        historique, code = [*deja["historique"]], d.code
    else:
        for v in op.lister("D"):
            if {v.donnees["a1"], v.donnees["a2"]} == {a1, a2}:
                raise Invalide(f"Cet écart est déjà qualifié en {v.code}. Révisez-le dans sa fiche.", ecart=v.code)
        code = op.creer("D", contenu, titre=f"{a1} et {a2} : {e.categorie.replace('_', ' ')}", etat="ouvert", deps=[Dep(a1, "contradiction"), Dep(a2, "contradiction")]).code
        historique = []
    historique.append({"categorie": e.categorie, "motif": e.motif, "par": op.ctx.user.nom if op.ctx.user else op.ctx.origine})
    alertes = [f"Le serveur proposait « {p['proposee'].replace('_', ' ')} »."] if p["proposee"] != e.categorie else []
    return Sortie({"ecart": code, "categorie": e.categorie, "motif": e.motif, "autre_explication": e.autre_explication, "proposee": p["proposee"], "obstacles_a_la_contradiction": p["obstacles"],
                   "initiale": historique[0]["categorie"], "historique": historique}, alertes=alertes)


class Formuler(Entree):
    proposition_1: str = Field(min_length=5, title="Première proposition")
    proposition_2: str = Field(min_length=5, title="Proposition incompatible")
    objet: str = Field(min_length=2, title="Objet exact")
    lieu: str | None = Field(None, title="Lieu")
    instant: str = Field(min_length=2, title="Instant ou période exacte")


@operation("M16.3", Formuler)
def formuler(op: Op, e: Formuler) -> Sortie:
    s1, s2 = op.section(1), op.section(2)
    if s2["categorie"] != "contradiction_stricte":
        raise Invalide(f"L'écart est classé « {s2['categorie'].replace('_', ' ')} ». Seule une contradiction stricte oppose deux propositions. Marquez cette opération sans objet, avec ce motif.")
    for t in (e.proposition_1, e.proposition_2):
        if m := _DESIGNE.search(t):
            raise Invalide(f"« {m.group()} » désigne lequel se trompe. La contradiction dit seulement que les deux ne peuvent pas être vraies ensemble.")
    sans_jugement(e.proposition_1, e.proposition_2)
    for t in (e.proposition_1, e.proposition_2):
        if not recits.porte(t, e.objet):
            raise Invalide(f"La proposition « {t} » ne parle pas de l'objet annoncé, « {e.objet} ».")
    if recits.sans_accent(e.proposition_1) == recits.sans_accent(e.proposition_2):
        raise Invalide("Les deux propositions sont identiques.")
    return Sortie({"propositions": [{"texte": e.proposition_1, "appui": s1["cotes"][0]["code"]}, {"texte": e.proposition_2, "appui": s1["cotes"][1]["code"]}],
                   "perimetre": {"objet": e.objet, "lieu": e.lieu, "instant": e.instant}, "constat": "Ces deux propositions ne peuvent pas être vraies ensemble dans ce périmètre. Rien ici ne dit laquelle est fausse."},
                  alertes=[] if e.lieu else ["Lieu non précisé : deux objets semblables en deux lieux lèveraient la contradiction."])


EXPLICATIONS = {"erreur_de_compte_rendu": "erreur de compte rendu", "variation_d_horloge": "variation d'horloge", "approximation": "approximation", "meprise": "méprise",
                "information_ulterieure": "information ultérieure", "deformation_intentionnelle": "déformation intentionnelle"}


class Explication(Entree):
    explication: Literal["erreur_de_compte_rendu", "variation_d_horloge", "approximation", "meprise", "information_ulterieure", "deformation_intentionnelle"] = Field(title="Explication")
    resultat: Literal["possible", "ecartee", "non_testee"] = Field(title="Résultat du contrôle")
    constat: str = Field(min_length=5, title="Ce qui a été contrôlé")
    passage: str | None = Field(None, title="Passage", json_schema_extra={"widget": "citation"})


class Eprouver(Entree):
    essais: list[Explication] = Field(default=[], title="Explications mises à l'épreuve")


@operation("M16.4", Eprouver)
def eprouver(op: Op, e: Eprouver) -> Sortie:
    s1 = op.section(1)
    op.section(2)
    # Ce que le dossier contient déjà et qui oriente chaque contrôle.
    indices = {k: [] for k in EXPLICATIONS}
    for c in s1["cotes"]:
        if c["certitude"] in ("approximative", "incertaine") or any(n["nature"] in ("approximation", "doute") for n in recits.nuances(c["extrait"])):
            indices["approximation"].append(f"{c['code']} : formulation approximative ou réservée")
        if c["nature"] == "propos_rapporte" or any(n["nature"] == "ouï-dire" for n in recits.nuances(c["extrait"])):
            indices["erreur_de_compte_rendu"].append(f"{c['code']} : propos rapporté")
        if c["perception_negative"]:
            indices["meprise"].append(f"{c['code']} : absence de perception")
        if c["temps"] and recits.heures(c["temps"]) or recits.heures(c["extrait"]):
            indices["variation_d_horloge"].append(f"{c['code']} : heure dont l'horloge est à identifier")
    for v in op.lister("ENTR"):
        for c in s1["cotes"]:
            if v.donnees["source"] == piece(c["ref"]) and (xs := [x for x in v.donnees["expositions"] if x["statut"] != "inconnu"]):
                indices["information_ulterieure"].append(f"{c['code']} : {len(xs)} exposition(s) relevée(s) en {v.code}")
    res, alertes = {}, []
    for x in e.essais:
        if x.explication in res:
            raise Invalide(f"« {EXPLICATIONS[x.explication]} » est donnée deux fois.")
        if x.explication == "deformation_intentionnelle" and x.resultat == "possible" and not x.passage:
            raise Invalide("Une déformation intentionnelle ne se présume pas : sans passage qui la rende possible, laissez-la non testée.")
        if x.explication != "deformation_intentionnelle":
            sans_jugement(x.constat)
        if x.resultat == "ecartee" and indices[x.explication] and not x.passage:
            raise Invalide(f"« {EXPLICATIONS[x.explication]} » : le dossier contient un indice contraire ({indices[x.explication][0]}). L'écarter exige un passage.")
        c = citer(op, x.passage) if x.passage else None
        res[x.explication] = {**x.model_dump(), "passage": c[0] if c else None}
    tous = [res.get(k) or {"explication": k, "resultat": "non_testee", "constat": None, "passage": None} for k in EXPLICATIONS]
    for x in tous:
        x["libelle"], x["indices"] = EXPLICATIONS[x["explication"]], indices[x["explication"]]
    reste = [x["libelle"] for x in tous if x["resultat"] == "non_testee"]
    if any(x["resultat"] == "possible" for x in tous if x["explication"] != "deformation_intentionnelle") and res.get("deformation_intentionnelle", {}).get("resultat") == "possible":
        alertes.append("Une explication ordinaire reste possible : la déformation intentionnelle ne peut pas être retenue seule.")
    return Sortie({"explications": tous, "possibles": [x["explication"] for x in tous if x["resultat"] == "possible"]}, "partielle" if reste else "realisee", f"Non testées : {', '.join(reste)}." if reste else "", alertes)


class Impact(Entree):
    hypothese: str = Field(title="Hypothèse", json_schema_extra={"widget": "ref:H"})
    effet: Literal["fragilise", "sans_effet", "compatible", "inconnu"] = Field(title="Effet de l'écart")
    motif: str = Field(min_length=5, title="Motif")


class TestNouveau(Entree):
    question: str = Field(min_length=5, title="Question du test")
    critere_lecture: str = Field(min_length=3, title="Critère de lecture")
    si_favorable: str = Field(min_length=3, title="Si le résultat rend l'écart apparent")
    si_defavorable: str = Field(min_length=3, title="Si le résultat confirme l'écart")
    si_inexploitable: str = Field(min_length=3, title="Si le résultat est inexploitable")


class Resoudre(Entree):
    impacts: list[Impact] = Field(default=[], title="Effet sur chaque hypothèse")
    meilleure_concurrente: Literal["erreur_de_compte_rendu", "variation_d_horloge", "approximation", "meprise", "information_ulterieure", "deformation_intentionnelle"] | None = Field(None, title="Meilleure explication concurrente")
    piece_attendue: str = Field(min_length=3, title="Pièce qui permettrait de reclasser l'écart")
    test: str | None = Field(None, title="Test existant", json_schema_extra={"widget": "ref:T"})
    nouveau_test: TestNouveau | None = Field(None, title="Nouveau test")
    resolution: str | None = Field(None, title="Passage qui résout l'écart", description="L'écart résolu reste au dossier", json_schema_extra={"widget": "citation"})


@operation("M16.5", Resoudre)
def resoudre(op: Op, e: Resoudre) -> Sortie:
    s2, s4 = op.section(2), op.section(4)
    d, hs = op.objet(s2["ecart"], "D"), {v.code: v for v in op.lister("H")}
    effets = {}
    for i in e.impacts:
        if i.hypothese not in hs:
            raise Invalide(f"Hypothèse {i.hypothese} inconnue.")
        sans_jugement(i.motif)
        effets[i.hypothese] = {"hypothese": i.hypothese, "effet": i.effet, "motif": i.motif}
    if e.meilleure_concurrente and e.meilleure_concurrente not in s4["possibles"]:
        raise Invalide(f"« {EXPLICATIONS[e.meilleure_concurrente]} » n'a pas été trouvée possible en M16.4.")
    if s4["possibles"] and not e.meilleure_concurrente:
        raise EnAttente(f"Choisissez la meilleure explication concurrente parmi : {', '.join(EXPLICATIONS[x] for x in s4['possibles'])}.")
    if e.test and e.nouveau_test:
        raise Invalide("Un test existant ou un nouveau, pas les deux.")
    test = e.test or (op.art.sortie(5) or {}).get("test") or d.donnees["test"]
    if e.test:
        op.objet(e.test, "T")
    elif e.nouveau_test and not (op.art.sortie(5) or {}).get("test_cree"):
        test = op.creer("T", {"hypotheses": sorted(effets), **e.nouveau_test.model_dump(), "support_vise": e.piece_attendue}, titre=e.nouveau_test.question, deps=[d.code, *sorted(effets)]).code
    resolution = op.citer(e.resolution)["ref"] if e.resolution else None
    statut = "resolu" if resolution or s2["categorie"] == "apparence_resolue" else "ouvert"
    enrichir(op, d, {**d.donnees, "test": test, "statut": statut}, [Dep(resolution, "soutien")] if resolution else [], motif="résolution" if resolution else "test rattaché")
    motif = []
    if manquent := sorted(set(hs) - set(effets)):
        motif.append(f"Effet non étudié sur {', '.join(manquent)}")
    if not test and statut == "ouvert":
        motif.append("Aucun test ne permettrait encore de reclasser l'écart")
    return Sortie({"ecart": d.code, "impacts": list(effets.values()), "meilleure_concurrente": e.meilleure_concurrente, "piece_attendue": e.piece_attendue, "test": test, "test_cree": bool((op.art.sortie(5) or {}).get("test_cree") or e.nouveau_test and not e.test), "resolution": resolution, "statut": statut},
                  "partielle" if motif else "realisee", ". ".join(motif) + "." if motif else "")


@vues("M16")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s := art.sortie(1):
        g, d = ({"titre": f"{c['code']}{', ' + c['locuteur'] if c['locuteur'] else ''}", "blocs": [{"type": "citation", "titre": c["enonce"], "ref": c["ref"], "texte": c["extrait"], "locuteur": c["locuteur"]}]} for c in s["cotes"])
        res.append({"type": "comparaison", "titre": "Les deux énoncés", "gauche": g, "droite": d})
        res.append(lignes("Critères de comparabilité", ["Critère", s["cotes"][0]["code"], s["cotes"][1]["code"], "Confirmé", "Motif"],
                          [[c["libelle"], *c["valeurs"], {"etat": {"oui": "verifie", "non": "contestee", "inconnu": "attente"}[c["verdict"]], "texte": c["verdict"]}, c["motif"]] for c in s["criteres"]]))
    if s := art.sortie(2):
        res.append(lignes("Qualification", ["Écart", "Catégorie", "Motif", "Autre explication"], [[{"ref": s["ecart"]}, s["categorie"].replace("_", " "), s["motif"], s["autre_explication"]]]))
        if len(s["historique"]) > 1:
            res.append(lignes("Classements successifs", ["Rang", "Catégorie", "Motif", "Par"], [[i, h["categorie"].replace("_", " "), h["motif"], h["par"]] for i, h in enumerate(s["historique"], 1)]))
    if s := art.sortie(3):
        res.append({"type": "texte", "titre": "Propositions incompatibles", "paragraphes": [*(p["texte"] for p in s["propositions"]), f"Périmètre : {s['perimetre']['objet']}, {s['perimetre']['lieu'] or 'lieu non précisé'}, {s['perimetre']['instant']}.", s["constat"]]})
    if s := art.sortie(4):
        res.append(lignes("Explications concurrentes", ["Explication", "Résultat", "Contrôle", "Indices au dossier"], [[x["libelle"], x["resultat"].replace("_", " "), x["constat"], " ; ".join(x["indices"])] for x in s["explications"]]))
    if s := art.sortie(5):
        res.append(lignes("Effet sur les hypothèses", ["Hypothèse", "Effet", "Motif"], [[{"ref": i["hypothese"]}, i["effet"].replace("_", " "), i["motif"]] for i in s["impacts"]]))
        res.append({"type": "liste", "titre": "Résolution", "elements": [f"Pièce attendue : {s['piece_attendue']}", *([{"ref": s["test"]}] if s["test"] else []), f"Statut : {'résolu' if s['statut'] == 'resolu' else 'ouvert'}"]})
    return res
