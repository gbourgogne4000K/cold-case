"""M14 • Suivre une version dans le temps : les entretiens successifs d'une même personne, question par question."""
from __future__ import annotations

from difflib import SequenceMatcher
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.analysis import temps
from backend.documents import recits
from backend.documents.partage import citer, lignes, piece
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot
from backend.storage.models import Source, Unite

C = {"widget": "citation"}


class Cellule(Entree):
    entretien: str = Field(title="Entretien", json_schema_extra={"widget": "ref:ENTR"})
    reponse: str | None = Field(None, title="Réponse", description="Vide : la personne n'en parle pas", json_schema_extra=C)
    texte: str | None = Field(None, title="Partie de la réponse qui traite ce sujet")
    question: str | None = Field(None, title="Question posée sur ce point", description="Vide : reprise de M13.2, ou jamais demandé", json_schema_extra=C)


class Theme(Entree):
    theme: str = Field(min_length=2, title="Sujet")
    question: str = Field(min_length=5, title="Question précise", description="Un seul objet, un seul instant")
    cellules: list[Cellule] = Field(min_length=1, title="Réponses par entretien")


class Grille(Entree):
    personne: str = Field(title="Personne codée")
    entretiens: list[str] = Field(default=[], title="Entretiens", description="Vide : tous ceux de cette personne", json_schema_extra={"widget": "ref:ENTR"})
    themes: list[Theme] = Field(min_length=1, title="Sujets suivis")


@operation("M14.1", Grille)
def grille(op: Op, e: Grille) -> Sortie:
    ents = [op.objet(c, "ENTR") for c in dict.fromkeys(e.entretiens)] if e.entretiens else [v for v in op.lister("ENTR") if v.donnees["personne"] == e.personne]
    if autres := [v.code for v in ents if v.donnees["personne"] != e.personne]:
        raise Invalide(f"Ces entretiens concernent une autre personne : {', '.join(autres)}. Comparer plusieurs observateurs relève de M15.")
    if not ents:
        raise EnAttente(f"Aucun entretien de {e.personne}. Décrivez-les d'abord en M13.1.")
    if sans := [v.code for v in ents if not v.donnees["date"]]:
        raise EnAttente(f"Date inconnue pour {', '.join(sans)} : l'ordre des versions ne peut pas être établi.")
    ents.sort(key=lambda v: (v.donnees["date"], v.code))
    codes, alertes = [v.code for v in ents], []
    memes = [f"{a.code} et {b.code}" for a, b in zip(ents, ents[1:], strict=False) if a.donnees["date"] == b.donnees["date"]]
    if memes:
        alertes.append(f"Même date pour {', '.join(memes)} : leur ordre n'est pas établi.")
    par = {v.code: v.donnees for v in ents}
    themes, usages = [], {}
    for t in e.themes:
        if t.theme in [x["theme"] for x in themes]:
            raise Invalide(f"Le sujet « {t.theme} » est donné deux fois.")
        cellules = {}
        for c in t.cellules:
            if c.entretien not in par:
                raise Invalide(f"{c.entretien} n'est pas dans cette grille.")
            if c.entretien in cellules:
                raise Invalide(f"« {t.theme} » : deux réponses pour {c.entretien}. Une correction dans le même entretien se note en M14.4, deux sujets se séparent en deux lignes.")
            d, r, q = par[c.entretien], None, None
            if c.reponse:
                r, a = citer(op, c.reponse, c.texte)
                r = {"ref": r["ref"], "texte": c.texte or r["texte"]}
                alertes += a
                usages.setdefault((r["ref"], r["texte"]), []).append(t.theme)
            question = c.question or next((s["question"] for s in d["segments"] if r and s["ref"] == r["ref"].split("[")[0]), None)
            if question:
                q = op.citer(question)
            for x in (r, q):
                if x and piece(x["ref"]) != d["source"]:
                    raise Invalide(f"{x['ref']} ne vient pas du support de {c.entretien}.")
            cellules[c.entretien] = {"entretien": c.entretien, "reponse": r, "question": q, "etat": "repondu" if r else "demande_sans_reponse" if q else "non_demande"}
        themes.append({"theme": t.theme, "question": t.question, "cellules": [cellules.get(c) or {"entretien": c, "reponse": None, "question": None, "etat": "non_demande"} for c in codes]})
    for (ref, _), ts in usages.items():
        if len(ts) > 1:
            alertes.append(f"{ref} sert à plusieurs sujets ({', '.join(ts)}) : isolez les mots propres à chacun.")
    return Sortie({"personne": e.personne, "entretiens": [{"code": v.code, "date": v.donnees["date"], "source": v.donnees["source"], "langue": v.donnees["langue"]} for v in ents], "themes": themes},
                  "partielle" if len(ents) < 2 else "realisee", "Un seul entretien : rien à comparer dans le temps." if len(ents) < 2 else "", alertes, titre=f"Versions de {e.personne}")


class Formuler(Entree):
    themes: list[str] = Field(default=[], title="Sujets", description="Vide : tous")


@operation("M14.2", Formuler)
def formuler(op: Op, e: Formuler) -> Sortie:
    s1 = op.section(1)
    if inconnus := sorted(set(e.themes) - {t["theme"] for t in s1["themes"]}):
        raise Invalide("Sujets absents de la grille.", sujets=inconnus)
    res, sans_question = [], []
    for t in s1["themes"]:
        if e.themes and t["theme"] not in e.themes:
            continue
        premiere, versions = None, []
        for c in t["cellules"]:
            if not c["reponse"]:
                continue
            op.citer(c["reponse"]["ref"], c["reponse"]["texte"])
            texte = c["reponse"]["texte"]
            mots = texte.split()
            v = {"entretien": c["entretien"], "ref": c["reponse"]["ref"], "texte": texte, "question": c["question"], "nuances": recits.nuances(texte),
                 "corrections": [m.group() for m in recits.CORRECTION.finditer(texte)], "marques": recits.marques(texte), "premiere": premiere is None}
            if premiere is not None:
                ops = SequenceMatcher(None, premiere, mots, autojunk=False).get_opcodes()
                v["retire"] = [" ".join(premiere[a:b]) for o, a, b, _, _ in ops if o in ("delete", "replace")]
                v["ajoute"] = [" ".join(mots[a:b]) for o, _, _, a, b in ops if o in ("insert", "replace")]
            else:
                premiere = mots
            if not c["question"]:
                sans_question.append(c["reponse"]["ref"])
            versions.append(v)
        res.append({"theme": t["theme"], "versions": versions})
    if not any(x["versions"] for x in res):
        raise EnAttente("Aucune réponse dans ces sujets : il n'y a pas de formulation à comparer.")
    return Sortie({"themes": res}, alertes=[f"Question adjacente inconnue pour {', '.join(dict.fromkeys(sans_question))} : un propos hors question ne se compare pas comme une réponse."] if sans_question else [])


class Valeur(Entree):
    theme: str = Field(title="Sujet")
    entretien: str = Field(title="Entretien", json_schema_extra={"widget": "ref:ENTR"})
    valeur: str = Field(min_length=1, title="Ce qui est dit", description="Une heure, une couleur, un état, avec les mots de la réponse")
    polarite: Literal["affirmative", "negative", "indeterminee"] = Field("affirmative", title="Polarité")


class Reperer(Entree):
    valeurs: list[Valeur] = Field(default=[], title="Réponses codées", description="Une heure unique dans la réponse est lue sans saisie")


@operation("M14.3", Reperer)
def reperer(op: Op, e: Reperer) -> Sortie:
    s1, codes = op.section(1), {}
    cellules = {(t["theme"], c["entretien"]): c for t in s1["themes"] for c in t["cellules"]}
    for v in e.valeurs:
        c = cellules.get((v.theme, v.entretien))
        if c is None or not c["reponse"]:
            raise Invalide(f"Aucune réponse sur « {v.theme} » en {v.entretien}.")
        if not recits.dans_le_texte(v.valeur, c["reponse"]["texte"]):
            raise Invalide(f"« {v.valeur} » ne se lit pas dans {c['reponse']['ref']}. Codez les mots de la réponse, pas leur interprétation.")
        if any(n["nature"] == "absence de souvenir" for n in recits.nuances(c["reponse"]["texte"])) and v.polarite != "indeterminee":
            raise Invalide(f"{c['reponse']['ref']} exprime une absence de souvenir : la polarité reste indéterminée.")
        codes[(v.theme, v.entretien)] = {"valeur": v.valeur, "polarite": v.polarite}
    res, manquent = [], []
    for t in s1["themes"]:
        suite, avant = [], None
        for c in t["cellules"]:
            x = codes.get((t["theme"], c["entretien"]))
            if x is None and c["reponse"]:
                hs = {h["secondes"] for h in recits.heures(c["reponse"]["texte"]) if h["secondes"] is not None}
                x = {"valeur": temps.afficher_heure(hs.pop()), "polarite": "affirmative", "lue": True} if len(hs) == 1 and not recits.mots_decisifs(c["reponse"]["texte"])["negation"] else None
                if x is None:
                    manquent.append(f"{t['theme']} en {c['entretien']}")
            etat = {"demande": bool(c["question"]), "repondu": bool(c["reponse"]), "valeur": None, "polarite": "indeterminee", **(x or {})}
            evol = recits.evolution(avant, etat)
            suite.append({"entretien": c["entretien"], "ref": (c["reponse"] or {}).get("ref"), **etat, "evolution": evol})
            if etat["repondu"] or etat["demande"]:   # un point jamais abordé n'efface pas ce qui a été dit avant
                avant = etat if etat["repondu"] or avant is None or not avant["repondu"] else {**avant}
        res.append({"theme": t["theme"], "suite": suite, "ecarts_a_verifier": [x["entretien"] for x in suite if x["evolution"] in recits.OPPOSEES],
                    "disparitions": [x["entretien"] for x in suite if x["evolution"] == "omission"], "tardives": [x["entretien"] for x in suite if x["evolution"] == "apparition_tardive"]})
    alertes = [f"« {x['theme']} » : premières réponses différentes, à confronter aux corrections faites dans le même entretien (M14.4)." for x in res if x["ecarts_a_verifier"]]
    return Sortie({"themes": res, "regles": recits.VERSION}, "partielle" if manquent else "realisee", f"Réponses non codées : {' ; '.join(manquent)}." if manquent else "", alertes)


class Correction(Entree):
    theme: str = Field(title="Sujet")
    entretien: str = Field(title="Entretien", json_schema_extra={"widget": "ref:ENTR"})
    passage: str = Field(title="Passage où la personne se reprend", json_schema_extra=C)
    valeur: str = Field(min_length=1, title="Valeur corrigée")
    polarite: Literal["affirmative", "negative", "indeterminee"] = Field("affirmative", title="Polarité")


class Corriger(Entree):
    corrections: list[Correction] = Field(default=[], title="Rectifications de la personne")
    ecartees: list[str] = Field(default=[], title="Passages examinés sans rapport", description="Repères proposés par le serveur qui ne corrigent pas ce sujet", json_schema_extra=C)


@operation("M14.4", Corriger)
def corriger(op: Op, e: Corriger) -> Sortie:
    s1, s3 = op.section(1), op.section(3)
    pieces = {x["code"]: x["source"] for x in s1["entretiens"]}
    cellules = {(t["theme"], x["entretien"]): x for t in s3["themes"] for x in t["suite"]}
    corrigees: dict[tuple, dict] = {}
    for c in e.corrections:
        cle = (c.theme, c.entretien)
        x = cellules.get(cle)
        if x is None or not x["ref"]:
            raise Invalide(f"Aucune réponse à corriger sur « {c.theme} » en {c.entretien}.")
        p, _ = citer(op, c.passage)
        if piece(p["ref"]) != pieces[c.entretien]:
            raise Invalide(f"{p['ref']} vient d'un autre entretien. Une version ultérieure se compare, elle ne rectifie pas la première sur place.")
        if not _apres(op, x["ref"], p["ref"]):
            raise Invalide(f"{p['ref']} précède la réponse qu'il corrigerait ({x['ref']}).")
        if not recits.dans_le_texte(c.valeur, p["texte"]):
            raise Invalide(f"« {c.valeur} » ne se lit pas dans {p['ref']}.")
        if cle in corrigees:
            raise Invalide(f"Deux corrections pour « {c.theme} » en {c.entretien} : gardez la dernière en date.")
        corrigees[cle] = {"passage": p, "valeur": c.valeur, "polarite": c.polarite}
    traites = {c["passage"]["ref"] for c in corrigees.values()} | {op.citer(r)["ref"] for r in e.ecartees}
    res, candidats, persistants, fragiles = [], [], [], []
    for t in s3["themes"]:
        suite, avant = [], None
        for x in t["suite"]:
            k = corrigees.get((t["theme"], x["entretien"]))
            final = {**x, **({"valeur": k["valeur"], "polarite": k["polarite"]} if k else {})}
            final["evolution"] = recits.evolution(avant, final)
            final["rectification"] = {"avant": x["valeur"], "apres": k["valeur"], "passage": k["passage"], "premiere_formulation": x["ref"]} if k else None
            suite.append(final)
            if final["repondu"]:
                avant = final
        ecarts = [x for x in suite if x["evolution"] in recits.OPPOSEES]
        # Avant de retenir un écart, on relit la suite de chaque entretien qui s'y trouve engagé.
        for x in suite:
            if (ecarts or x["rectification"] is None and x["entretien"] in t["ecarts_a_verifier"]) and x["ref"]:
                for u in _suite(op, x["ref"]):
                    ref = f"{pieces[x['entretien']]}@{u.transcription_rev}:{u.repere}"
                    if recits.CORRECTION.search(u.texte) and ref not in traites and ref not in [c["ref"] for c in candidats]:
                        candidats.append({"theme": t["theme"], "entretien": x["entretien"], "ref": ref, "texte": u.texte[:300]})
                _, a = citer(op, x["ref"])
                fragiles += [m for m in a if "faible confiance" in m]
        persistants += [{"theme": t["theme"], "entretien": x["entretien"], "evolution": x["evolution"], "ref": x["ref"]} for x in ecarts]
        res.append({"theme": t["theme"], "suite": suite})
    motif = []
    if candidats:
        motif.append(f"Reprises possibles à examiner avant de retenir un écart : {', '.join(c['ref'] for c in candidats)}")
    if fragiles:
        motif.append("Transcription fragile, à vérifier sur l'original")
    return Sortie({"themes": res, "rectifications": len(corrigees), "candidats": candidats, "ecarts_persistants": persistants, "fragiles": list(dict.fromkeys(fragiles))},
                  "partielle" if motif else "realisee", ". ".join(motif) + "." if motif else "", list(dict.fromkeys(fragiles)))


def _bornes(op: Op, ref: str):
    ex = depot.citer(op.ctx, ref)
    return op.ctx.db.get(Unite, ex.unite_debut), ex


def _apres(op: Op, premier: str, second: str) -> bool:
    (a, xa), (b, xb) = _bornes(op, premier), _bornes(op, second)
    if (a.type, a.numero) != (b.type, b.numero):
        return a.type == b.type and b.numero > a.numero
    return xb.debut is not None and (xa.fin is None or xb.debut >= (xa.debut or 0)) and premier != second


def _suite(op: Op, ref: str) -> list[Unite]:
    u, _ = _bornes(op, ref)
    return list(op.ctx.db.scalars(select(Unite).where(Unite.source_id == u.source_id, Unite.transcription_rev == u.transcription_rev, Unite.type == u.type, Unite.numero > u.numero).order_by(Unite.numero)))


class Essai(Entree):
    theme: str = Field(title="Sujet")
    test: Literal["referent", "instant", "traduction", "contexte"] = Field(title="Changement testé")
    resultat: Literal["explique", "n_explique_pas", "indetermine"] = Field(title="Résultat")
    constat: str = Field(min_length=5, title="Constat")
    passage: str | None = Field(None, title="Passage", json_schema_extra=C)


class Tester(Entree):
    essais: list[Essai] = Field(default=[], title="Explications essayées")


@operation("M14.5", Tester)
def tester(op: Op, e: Tester) -> Sortie:
    s1, s4 = op.section(1), op.section(4)
    themes = {t["theme"] for t in s1["themes"]}
    persistants = sorted({x["theme"] for x in s4["ecarts_persistants"]})
    essais = {}
    for x in e.essais:
        if x.theme not in themes:
            raise Invalide(f"Sujet « {x.theme} » absent de la grille.")
        if x.resultat == "explique" and not x.passage:
            raise Invalide(f"« {x.theme} », {x.test} : dire qu'un changement explique l'écart exige le passage qui le montre.")
        essais[(x.theme, x.test)] = {**x.model_dump(), "passage": op.citer(x.passage)["ref"] if x.passage else None}
    # Récits auxquels la personne a pu être exposée entre deux entretiens.
    intervalles, ents = [], s1["entretiens"]
    autres = [v for v in op.lister("ENTR") if v.donnees["personne"] != s1["personne"] and v.donnees["date"]]
    sources = [s for s in op.ctx.db.scalars(select(Source).where(Source.id.in_(depot.sources_visibles(op.ctx)), Source.date_document.is_not(None))) if s.code not in {x["source"] for x in ents}]
    for a, b in zip(ents, ents[1:], strict=False):
        declarees = [x for x in op.objet(b["code"], "ENTR").donnees["expositions"] if x["date"] is None or a["date"] <= x["date"] <= b["date"]]
        publies = [s.code for s in sources if a["date"] <= s.date_document <= b["date"] and s.code not in {v.donnees["source"] for v in autres}]
        for c in publies:
            op.dependre(c, "perimetre")
        intervalles.append({"de": a["code"], "a": b["code"], "expositions_declarees": declarees, "pieces_de_la_periode": publies,
                            "entretiens_d_autres_personnes": [v.code for v in autres if a["date"] <= v.donnees["date"] <= b["date"]],
                            "langues": [a["langue"], b["langue"]] if a["langue"] != b["langue"] else None})
    manquent = [f"{t} ({n})" for t in persistants for n in ("referent", "instant", "traduction", "contexte") if (t, n) not in essais]
    alertes = [f"Entre {i['de']} et {i['a']}, exposition possible à {', '.join([*i['pieces_de_la_periode'], *i['entretiens_d_autres_personnes']])}." for i in intervalles
               if i["pieces_de_la_periode"] or i["entretiens_d_autres_personnes"]]
    alertes += [f"Langue différente entre {i['de']} et {i['a']} : comparez les mots d'origine." for i in intervalles if i["langues"]]
    conclusions = {t: "explication trouvée" if any(x["resultat"] == "explique" for (u, _), x in essais.items() if u == t) else "écart ouvert" for t in persistants}
    return Sortie({"essais": list(essais.values()), "intervalles": intervalles, "ecarts": conclusions, "mention": "Une variation n'indique ni mensonge ni vérité. Elle dit quoi vérifier."},
                  "partielle" if manquent else "realisee", f"Explications non essayées : {', '.join(manquent)}." if manquent else "", alertes)


@vues("M14")
def _vues(art: Artefact) -> list[dict]:
    res, s1 = [], art.sortie(1)
    if not s1:
        return res
    s = art.sortie(4) or art.sortie(3)
    finales = {(t["theme"], x["entretien"]): x for t in (s or {"themes": []})["themes"] for x in t["suite"]}

    def case(t, c):
        x = finales.get((t["theme"], c["entretien"]))
        refs = [r for r in ((c["reponse"] or {}).get("ref"), (c["question"] or {}).get("ref"), ((x or {}).get("rectification") or {}).get("passage", {}).get("ref")) if r]
        if not c["reponse"]:
            return {"etat": c["etat"], "texte": "jamais demandé" if c["etat"] == "non_demande" else "demandé, sans réponse", "refs": refs}
        r = (x or {}).get("rectification")
        texte = f"{r['avant']}, rectifié en {r['apres']}" if r else (x or {}).get("valeur") or c["reponse"]["texte"][:160]
        return {"etat": "rectifie" if r else (x or {}).get("evolution", "repondu"), "texte": texte, "refs": refs}
    res.append({"type": "matrice", "titre": f"Versions de {s1['personne']}", "lignes": [t["question"] for t in s1["themes"]], "colonnes": [f"{x['code']}, {x['date']}" for x in s1["entretiens"]],
                "cellules": [[case(t, c) for c in t["cellules"]] for t in s1["themes"]]})
    if s := art.sortie(2):
        for t in s["themes"]:
            res.append(lignes(f"Formulations : {t['theme']}", ["Entretien", "Passage", "Mots", "Question", "Nuances"],
                              [[v["entretien"], {"ref": v["ref"]}, v["texte"], {"ref": v["question"]["ref"]} if v["question"] else "inconnue", ", ".join(n["mots"] for n in v["nuances"])] for v in t["versions"]]))
    if s := art.sortie(4):
        res.append(lignes("Rectifications dans le même entretien", ["Sujet", "Entretien", "Première formulation", "Correction", "Valeur retenue"],
                          [[t["theme"], x["entretien"], {"ref": x["rectification"]["premiere_formulation"]}, {"ref": x["rectification"]["passage"]["ref"]}, x["rectification"]["apres"]] for t in s["themes"] for x in t["suite"] if x["rectification"]]))
        res.append({"type": "liste", "titre": "Écarts qui demeurent", "elements": [{"etat": "contestee", "texte": f"{x['theme']}, {x['entretien']} : {x['evolution']}"} for x in s["ecarts_persistants"]] or ["Aucun"]})
    if s := art.sortie(5):
        res.append(lignes("Entre deux entretiens", ["De", "À", "Expositions déclarées", "Pièces et récits de la période"],
                          [[{"ref": i["de"]}, {"ref": i["a"]}, "; ".join(x["description"] for x in i["expositions_declarees"]) or "aucune connue", ", ".join([*i["pieces_de_la_periode"], *i["entretiens_d_autres_personnes"]])] for i in s["intervalles"]]))
    return res
