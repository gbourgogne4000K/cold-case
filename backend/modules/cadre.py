"""Cadre des 52 modules.

Un module produit un artefact persistant (objet « MOD », code « M20-01 ») composé de sections, une par opération.
Chaque opération Mnn.k est une fonction serveur avec une entrée Pydantic typée et une route propre dans OpenAPI.

    class EntreeX(Entree): ...

    @operation("M20.1", EntreeX)
    def fenetre(op: Op, e: EntreeX) -> Sortie:
        ex = op.citer("S001@1:L02")               # citation résolue par le serveur, dépendance enregistrée
        a = op.objet("E001")                       # lit un objet et enregistre la dépendance
        c = op.calcul("fenetre", "1.0", params, resultat)   # résultat reproductible, objet CALC
        return Sortie({"depart": ...})

    @vues("M20")
    def _(art: Artefact) -> list[dict]: ...

Règles :
- manque une entrée ou une décision humaine : lever EnAttente("motif") ; rien n'est inventé ;
- entrée incohérente : lever Invalide("motif") ;
- la même entrée rejouée après une correction de source donne la section recalculée (`rejouer`).
"""
from __future__ import annotations

import hashlib
import importlib
import json
import pkgutil
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import func, select

from backend.config import RACINE
from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import EnAttente, ErreurMetier, Interdit, Introuvable, Invalide
from backend.domain.objets import Calcul
from backend.storage import depot
from backend.storage.depot import Dep, Vue
from backend.storage.models import Objet, OperationMethode, Revision, Unite


_REPERE = re.compile(r"^S\d+(@\d+)?:\S")


class Entree(BaseModel):
    """Base des entrées d'opération. Champ inconnu = refus. Titres et descriptions servent au formulaire."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


@dataclass
class Sortie:
    """`section` est ce qui persiste. « partielle » exige un motif ; « realisee » exige une section non vide."""
    section: dict
    etat: Literal["realisee", "partielle"] = "realisee"
    motif: str = ""
    alertes: list[str] = field(default_factory=list)
    titre: str | None = None


@dataclass(frozen=True)
class DefOperation:
    id: str
    entree: type[Entree]
    fonction: Callable[[Op, Any], Sortie]
    permission: str
    rejouable: bool


OPERATIONS: dict[str, DefOperation] = {}
VUES: dict[str, Callable[[Artefact], list[dict]]] = {}


@dataclass
class Artefact:
    code: str
    module: str
    sections: dict[str, dict]
    vue: Vue | None = None

    def sortie(self, k: int | str) -> dict | None:
        """Section enregistrée de l'opération k, ou None si elle n'a pas été faite."""
        s = self.sections.get(str(k))
        return s["sortie"] if s else None

    def empreinte(self, k: int | str) -> str:
        """Empreinte du résultat de la section k. Le même résultat recalculé garde la même empreinte."""
        return hashlib.sha256(json.dumps(self.sortie(k), sort_keys=True).encode()).hexdigest()[:16]

    def perimee(self, k: int | str) -> tuple[str, str] | None:
        """(section à refaire, section qui a changé) si la section k repose, même indirectement, sur un résultat remplacé depuis.

        Une section enregistrée avant l'existence de « lus » ne dit pas ce qu'elle a lu : elle est tenue pour à jour.
        """
        lus = {j: e for j, e in sorted(self.sections.get(str(k), {}).get("lus", {}).items()) if j < str(k)}   # une section ne lit que celles qui la précèdent
        # La plus ancienne à refaire d'abord : c'est elle qu'il faut nommer.
        return next((c for j in lus if (c := self.perimee(j))), None) or next(((str(k), j) for j, e in lus.items() if self.empreinte(j) != e), None)

    def perimees(self) -> dict[str, tuple[str, str]]:
        return {k: c for k in sorted(self.sections) if (c := self.perimee(k))}


class Op:
    """Ce qu'une opération peut faire. Toute lecture passe par les droits et crée une dépendance."""

    def __init__(self, ctx: Ctx, art: Artefact, definition: DefOperation):
        self.ctx, self.art, self.definition = ctx, art, definition
        self.deps: list[Dep] = []
        self.calculs: list[str] = []
        self.crees: list[str] = []
        self.alertes: list[str] = []
        self.saisie: set[str] = set()
        self._parcourus: dict[str, list[str]] = {}
        self.lus: dict[str, str] = {}

    # lectures
    def citer(self, ref: str, texte: str | None = None, zone: dict | None = None, nature: str = "derivation") -> dict:
        from backend.documents import fidelite
        ex = depot.citer(self.ctx, ref, texte, zone)
        if ex.zone is None:
            # Une sélection exacte peut perdre la négation de sa phrase : elle reste citable, avec l'alerte.
            self.alertes += [a for a in fidelite.alertes(self.ctx, ex, texte) if a not in self.alertes]
        self.deps.append(Dep(ex.ref, nature))
        return {"ref": ex.ref, "texte": ex.texte}

    def source(self, code: str, nature: str = "derivation"):
        s = depot.source(self.ctx, code)
        self.deps.append(Dep(code, nature))
        return s

    def objet(self, code: str, categorie: str | tuple[str, ...] | None = None, nature: str = "derivation") -> Vue:
        v = depot.objet(self.ctx, code)
        cats = (categorie,) if isinstance(categorie, str) else categorie
        if cats and v.objet.categorie not in cats:
            raise Invalide(f"{code} n'est pas de catégorie {' ou '.join(cats)}.", ref=code)
        self.deps.append(Dep(code, nature))
        return v

    def lister(self, categorie: str, nature: str = "perimetre") -> list[Vue]:
        """Liste visible. Le résultat dépend du périmètre : une pièce ajoutée plus tard peut le changer."""
        vs = depot.lister(self.ctx, categorie)
        self.deps += [Dep(v.code, nature) for v in vs]
        return vs

    def dependre(self, ref: str, nature: str = "derivation") -> None:
        self.deps.append(Dep(ref, nature))

    def section(self, k: int) -> dict:
        """Section déjà faite de ce même artefact ; sinon l'opération attend, avec l'opération manquante nommée."""
        s = self.art.sortie(k)
        if s is None:
            raise EnAttente(f"Il faut d'abord {self.art.module}.{k}.", manque=f"{self.art.module}.{k}")
        if p := self.art.perimee(k):
            m = self.art.module
            raise EnAttente(f"{m}.{p[0]} a été calculée avant la dernière version de {m}.{p[1]}. Relancez d'abord {m}.{p[0]}.", manque=f"{m}.{p[0]}")
        self.lus[str(k)] = self.art.empreinte(k)
        return s

    def facultative(self, k: int) -> dict | None:
        """Section utile mais non obligatoire : None si elle n'a pas été faite ; faite, elle doit être à jour comme les autres."""
        return None if self.art.sortie(k) is None else self.section(k)

    def recopies(self, contenu) -> list[Dep]:
        """Garde automatique : un élément seulement parcouru (« perimetre ») dont le texte ressort dans `contenu` devient une dépendance pleine.

        Sont comparés les champs des objets, le titre et la cote des pièces, et le texte des passages dont `contenu` donne le repère.
        Les codes recopiés seuls sont traités par le dépôt, qui pose un lien « mention ».
        """
        pleins = {d.ref.split("@")[0].split(":")[0] for d in self.deps if d.nature != "perimetre"}
        codes = [c for c in dict.fromkeys(d.ref for d in self.deps if d.nature == "perimetre" and ":" not in d.ref) if c not in pleins]
        if not codes:
            return []
        sortis = [t for t in depot.textes_de(contenu) if t not in self.saisie]
        bloc, refs = "\n".join(sortis), {t for t in sortis if _REPERE.match(t)}
        res = []
        for c in codes:
            if c not in self._parcourus:
                self._parcourus[c] = self._textes(c)
            if any(t in bloc for t in self._parcourus[c]) or any(self._passage_repris(t, sortis) for t in refs if t.startswith((f"{c}@", f"{c}:"))):
                res.append(Dep(c))
        return res

    def _textes(self, code: str) -> list[str]:
        """Textes assez longs pour qu'une coïncidence soit exclue : deux mots et douze caractères au moins."""
        if code[0] == "S" and code[1:].isdigit():
            s = depot.source(self.ctx, code)
            ts = [s.titre, s.cote or ""]
        else:
            v = depot.objet(self.ctx, code)
            ts = [v.objet.titre, *depot.textes_de(v.donnees)]
        return [t for t in dict.fromkeys(ts) if len(t) >= 12 and " " in t.strip() and t not in self.saisie]

    def _passage_repris(self, ref: str, sortis: list[str]) -> bool:
        m = re.match(r"(S\d+)(?:@(\d+))?:([^\[#]+)", ref)
        s = depot.source(self.ctx, m[1])
        support = self.ctx.db.scalar(select(Unite.texte).where(Unite.source_id == s.id, Unite.transcription_rev == int(m[2] or s.transcription_rev), Unite.repere == m[3]).limit(1))
        if not support:   # plage de plusieurs unités ou repère libre : dans le doute, la fiche suit les droits de la pièce
            return True
        return any(t in support for t in sortis if len(t) >= 3 and t != ref) or (len(support) >= 3 and any(support in t for t in sortis))

    # écritures
    def creer(self, categorie: str, donnees: dict, *, titre: str = "", etat: str = "brouillon", deps: list[Dep | str] = (), code=None) -> Vue:
        v = depot.creer(self.ctx, categorie, donnees, titre=titre, etat=etat, code=code, module=self.art.module, deps=[*deps, *self.recopies([titre, donnees])],
                        motif=f"{self.definition.id}")
        self.crees.append(v.code)
        self.deps.append(Dep(v.code))
        return v

    def reviser(self, code: str, donnees: dict, **kw) -> Vue:
        kw.setdefault("motif", self.definition.id)
        if kw.get("deps") is not None:
            kw["deps"] = [*kw["deps"], *self.recopies(donnees)]
        v = depot.reviser(self.ctx, code, donnees, **kw)
        self.deps.append(Dep(v.code))
        return v

    def calcul(self, moteur: str, version: str, parametres: dict, resultat: dict, titre: str = "", *, hypotheses: list[str] = (), reserves: list[str] = ()) -> str:
        """Enregistre un résultat du noyau de calcul. Mêmes paramètres, même version, mêmes hypothèses et mêmes réserves = même CALC."""
        joints = {k: list(dict.fromkeys(v)) for k, v in (("hypotheses", hypotheses), ("reserves", reserves)) if v}
        empreinte = hashlib.sha256(json.dumps([moteur, version, parametres, *([joints] if joints else [])], sort_keys=True, default=str).encode()).hexdigest()
        for v in depot.lister(self.ctx, "CALC"):
            if v.donnees["empreinte"] == empreinte and v.donnees["resultat"] == json.loads(json.dumps(resultat, default=str)):
                code = v.code
                break
        else:
            contenu = Calcul.model_validate(json.loads(json.dumps({"moteur": moteur, "version": version, "parametres": parametres, "resultat": resultat, "empreinte": empreinte, **joints}, default=str)))
            code = depot.creer(self.ctx, "CALC", contenu.model_dump(mode="json", exclude_unset=True), titre=titre or moteur, etat="calcule",
                               module=self.art.module, deps=[Dep(d.ref, "calcul") for d in [*self.deps, *self.recopies([parametres, resultat, joints])] if d.nature != "perimetre"],
                               motif=self.definition.id, journal=False).code
        self.calculs.append(code)
        self.deps.append(Dep(code, "calcul"))
        return code


def operation(id_: str, entree: type[Entree], *, permission: str = droits.ECRIRE, rejouable: bool = True):
    """`rejouable=False` : geste humain (gel, décision, approbation) qu'aucun recalcul ne refait."""
    def deco(f):
        if id_ in OPERATIONS:
            raise RuntimeError(f"Opération {id_} définie deux fois")
        OPERATIONS[id_] = DefOperation(id_, entree, f, permission, rejouable)
        return f
    return deco


def vues(module: str):
    def deco(f):
        def affichables(art: Artefact) -> list[dict]:
            try:
                return f(art)
            except Exception:  # noqa: BLE001 - relancée si les sections s'accordent : seule une section périmée explique ce cas
                perimees = art.perimees()
                if not perimees:
                    raise
                return f(Artefact(art.code, art.module, {k: s for k, s in art.sections.items() if k not in perimees}, art.vue))
        VUES[module] = affichables
        return f
    return deco


@lru_cache(maxsize=1)
def catalogue() -> dict[str, dict]:
    return {m["id"]: m for m in json.loads((RACINE / "spec" / "modules.json").read_text(encoding="utf-8"))["modules"]}


@lru_cache(maxsize=1)
def extensions() -> dict[str, dict]:
    """Extensions transversales X01 à X07. Elles utilisent le même cadre, mais ne comptent pas parmi les 52 modules."""
    return {x["id"]: x for x in json.loads((RACINE / "spec" / "extensions.json").read_text(encoding="utf-8"))["extensions"]}


def definition(module: str) -> dict:
    d = catalogue().get(module) or extensions().get(module)
    if d is None:
        raise Introuvable("Module inconnu.")
    return d


def extension_active(ctx: Ctx, module: str) -> bool:
    """Désactivable par dossier, pour comparer l'application avec et sans elle."""
    return module[0] != "X" or module not in (ctx.case.politiques or {}).get("extensions_inactives", [])


def charger() -> None:
    """Importe tous les fichiers mNN_*.py et xNN_*.py du paquet."""
    import backend.modules as paquet
    for info in pkgutil.iter_modules(paquet.__path__):
        if info.name[0] in "mx" and info.name[1:3].isdigit():
            importlib.import_module(f"backend.modules.{info.name}")


# --- Lecture et exécution --------------------------------------------------------------------------

def _artefact(v: Vue) -> Artefact:
    return Artefact(v.code, v.objet.module, dict(v.donnees["sections"]), v)


def lire(ctx: Ctx, code: str, rev: int | None = None) -> Artefact:
    v = depot.objet(ctx, code, rev=rev)
    if v.objet.categorie != "MOD":
        raise Introuvable(f"{code} n'est pas une fiche de module.")
    return _artefact(v)


def artefacts(ctx: Ctx, module: str) -> list[Artefact]:
    return [_artefact(v) for v in depot.lister(ctx, "MOD", module=module)]


def presenter(art: Artefact) -> dict:
    o = art.vue.objet
    f = VUES.get(art.module)
    return {"code": art.code, "module": art.module, "titre": o.titre, "etat": o.etat, "rev": art.vue.revision.rev, "rev_courante": o.rev,
            "a_reexaminer": o.a_reexaminer, "motif_reexamen": o.motif_reexamen, "modifie_le": art.vue.revision.cree_le.isoformat(),
            "origine": art.vue.revision.origine, "ia": art.vue.ia,
            "sections": art.sections, "perimees": {k: f"{art.module}.{c[0]}" for k, c in art.perimees().items()}, "vues": f(art) if f else []}


def etat_operation(ctx: Ctx, op_id: str, etat: str, motif: str = "", sortie: str | None = None) -> OperationMethode:
    e = ctx.db.get(OperationMethode, (ctx.case.id, op_id))
    if e is None:
        e = OperationMethode(case_id=ctx.case.id, operation=op_id, sorties=[], etat="a_traiter", motif="")
        ctx.db.add(e)
    if sortie and sortie not in e.sorties:
        e.sorties = [*e.sorties, sortie]
    e.etat, e.motif, e.case_revision, e.modifie_le = etat, motif, ctx.case.revision, func.now()
    e.responsable = ctx.user.id if ctx.user else None
    ctx.db.flush()
    return e


def executer(ctx: Ctx, op_id: str, donnees: dict | Entree, *, artefact: str | None = None, rev_base: int | None = None,
             motif: str = "") -> dict:
    """Exécute Mnn.k sur une fiche (nouvelle si `artefact` est None) et persiste le résultat.

    EnAttente est consignée dans l'état de l'opération puis relancée : l'appelant valide la transaction et répond 409.
    """
    d = OPERATIONS.get(op_id)
    if d is None:
        raise Introuvable(f"Opération {op_id} inconnue.")
    ctx.exiger(d.permission)
    try:
        e = donnees if isinstance(donnees, d.entree) else d.entree.model_validate(donnees)
    except ValidationError as err:
        raise Invalide("Données de l'opération invalides.", operation=op_id,
                       champs=[{"champ": ".".join(map(str, x["loc"])), "message": x["msg"]} for x in err.errors()]) from None
    module, k = op_id.split(".")
    if not extension_active(ctx, module):
        raise Interdit(f"L'extension {module} est désactivée dans ce dossier.", extension=module)
    depot.verrouiller(ctx.db, ctx.case)
    if artefact:
        art = lire(ctx, artefact)
        if art.module != module:
            raise Invalide(f"{artefact} n'est pas une fiche {module}.")
    else:
        code = depot.prochain_code(ctx.db, ctx.case.id, f"{module}-", Objet, Objet.code, Objet.module == module, Objet.categorie == "MOD")
        art = Artefact(code, module, {})
    op = Op(ctx, art, d)
    op.saisie = set(depot.textes_de(e.model_dump(mode="json")))
    precedente, ctx.fiche = ctx.fiche, art.code
    try:
        with ctx.db.begin_nested():  # un échec ne laisse aucun objet fantôme
            s = d.fonction(op, e)
            s.alertes = list(dict.fromkeys([*s.alertes, *op.alertes]))
            if not s.section:
                raise Invalide(f"{op_id} n'a produit aucune sortie vérifiable.")
            if s.etat == "partielle" and not s.motif:
                raise Invalide(f"{op_id} partielle sans motif.")
            brut = json.loads(json.dumps(s.section, default=_json))
            op.deps += op.recopies([brut, s.motif, s.alertes, s.titre or ""])
            ancienne = art.sortie(k)
            art.sections = {**art.sections, k: {"entree": e.model_dump(mode="json"), "sortie": brut, "etat": s.etat, "motif": s.motif,
                                                "alertes": s.alertes, "calculs": op.calculs, "crees": op.crees, "lus": op.lus,
                                                "deps": [[x.ref, x.nature] for x in dict.fromkeys(op.deps)]}}
            deps = [Dep(r, n) for sec in art.sections.values() for r, n in sec["deps"]]
            titre = s.titre or (art.vue.objet.titre if art.vue else definition(module)["titre"])
            if art.vue:
                v = depot.reviser(ctx, art.code, {"sections": art.sections}, rev_base=rev_base, titre=titre, deps=deps, motif=motif or f"{op_id} : {definition(module)['titre']}")
            else:
                v = depot.creer(ctx, "MOD", {"sections": art.sections}, titre=titre, code=art.code, module=module, deps=deps, motif=motif or f"{op_id} : {definition(module)['titre']}")
    except EnAttente as att:
        etat_operation(ctx, op_id, "en_attente", att.message)
        depot.evenement(ctx, "operation", {"operation": op_id, "etat": "en_attente"})
        raise
    finally:
        ctx.fiche = precedente
    art.vue = v
    etat_operation(ctx, op_id, s.etat, s.motif, f"{art.code}#{k}")
    if ancienne is not None and ancienne != brut:
        # Les opérations suivantes de la fiche s'appuyaient sur l'ancien résultat.
        for j in art.sections:
            e2 = ctx.db.get(OperationMethode, (ctx.case.id, f"{module}.{j}"))
            if j > k and e2 is not None and e2.etat in ("realisee", "partielle") and f"{art.code}#{j}" in e2.sorties:
                etat_operation(ctx, e2.operation, "a_reexaminer", f"{op_id} a changé dans {art.code}")
    depot.evenement(ctx, "operation", {"operation": op_id, "etat": s.etat, "artefact": art.code})
    return {**presenter(art), "operation": op_id, "etat_operation": s.etat, "alertes": s.alertes, "crees": op.crees, "calculs": op.calculs}


def _json(v: Any):
    if isinstance(v, BaseModel):
        return v.model_dump(mode="json")
    from fractions import Fraction
    if isinstance(v, Fraction):
        return int(v) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"
    if isinstance(v, (set, frozenset)):
        return sorted(v)
    return str(v)


def sans_objet(ctx: Ctx, op_id: str, motif: str) -> dict:
    ctx.exiger(droits.ECRIRE)
    if op_id not in _toutes_operations():
        raise Introuvable(f"Opération {op_id} inconnue.")
    if not motif.strip():
        raise Invalide("« Sans objet » exige un motif.")
    depot.verrouiller(ctx.db, ctx.case)
    etat_operation(ctx, op_id, "sans_objet", motif.strip())
    depot.journaliser(ctx, objet=op_id, avant=None, apres="sans_objet", motif=motif.strip())
    return {"operation": op_id, "etat": "sans_objet", "motif": motif.strip()}


def verifier_entree(ctx: Ctx, op_id: str, donnees: dict, artefact: str | None = None) -> dict:
    """Essai à blanc d'une proposition : même code, puis annulation complète."""
    point = ctx.db.begin_nested()
    rev = ctx.case.revision
    try:
        r = executer(ctx, op_id, donnees, artefact=artefact)
        return {"valide": True, "apercu": r}
    except ErreurMetier as err:
        return {"valide": False, "code": err.code, "message": err.message, "details": err.details}
    finally:
        if point.is_active:
            point.rollback()
        ctx.db.refresh(ctx.case)
        assert ctx.case.revision == rev


def rejouer(ctx: Ctx, code: str, motif: str) -> dict:
    """Recalcule les sections rejouables d'une fiche avec leurs entrées d'origine, dans l'ordre des opérations.

    La révision précédente reste lisible. Un geste humain n'est jamais refait : il est signalé à revoir.
    """
    art = lire(ctx, code)
    avant = {k: s["sortie"] for k, s in art.sections.items()}
    a_revoir, erreurs = [], {}
    for k in sorted(avant):
        op_id = f"{art.module}.{k}"
        if not OPERATIONS[op_id].rejouable or art.sections[k]["crees"]:
            a_revoir.append(op_id)
            continue
        try:
            executer(ctx, op_id, art.sections[k]["entree"], artefact=code, motif=f"recalcul : {motif}")
        except ErreurMetier as err:
            erreurs[op_id] = err.message
    nouv = lire(ctx, code)
    apres = {k: s["sortie"] for k, s in nouv.sections.items()}
    if erreurs or a_revoir:
        nouv.vue.objet.a_reexaminer = True
        nouv.vue.objet.motif_reexamen = motif
    return {"code": code, "rev_avant": art.vue.revision.rev, "rev_apres": nouv.vue.objet.rev,
            "changees": [f"{art.module}.{k}" for k in avant if avant[k] != apres.get(k)], "avant": avant, "apres": apres,
            "a_revoir": a_revoir, "erreurs": erreurs}


@lru_cache(maxsize=1)
def _toutes_operations() -> frozenset[str]:
    return frozenset(o["id"] for m in [*catalogue().values(), *extensions().values()] for o in m["operations"])


def _sans_objet_ia(ctx: Ctx) -> set[str]:
    """Opérations dont la dernière déclaration « sans objet » vient d'une IA. Une personne qui la refait la reprend à son compte."""
    d, res = Revision.donnees, {}
    for op_id, origine in ctx.db.execute(select(d["objet"].astext, Revision.origine).join(Objet, Objet.id == Revision.objet_id)
                                         .where(Objet.case_id == ctx.case.id, Objet.categorie == "J", d["apres"].astext == "sans_objet").order_by(Revision.cree_le, func.length(Objet.code), Objet.code)):
        res[op_id] = origine
    return {k for k, v in res.items() if v == "ia"}


def etats(ctx: Ctx, annexe: bool = False) -> dict[str, dict]:
    """Les 260 états réels du dossier, ou ceux des extensions si `annexe`. Ni code ni motif d'une fiche que ce lecteur ne voit pas. Aucune ligne enregistrée = « à traiter »."""
    lus = {e.operation: e for e in ctx.db.scalars(select(OperationMethode).where(OperationMethode.case_id == ctx.case.id))}
    caches, declarees = depot.codes_masques(ctx), _sans_objet_ia(ctx)
    res = {}
    for m in (extensions() if annexe else catalogue()).values():
        for o in m["operations"]:
            e = lus.get(o["id"])
            sorties = [s for s in e.sorties if s.split("#")[0] not in caches] if e else []
            motif = e.motif if e else ""
            if e and (len(sorties) < len(e.sorties) and motif or depot.nomme_masque(motif, caches)):
                motif = "Motif non accessible : il porte sur un élément que vous ne pouvez pas voir."
            res[o["id"]] = {"operation": o["id"], "module": m["id"], "etat": e.etat if e else "a_traiter", "motif": motif,
                            "sorties": sorties, "disponible": o["id"] in OPERATIONS, "ia": "non_relu" if e and e.etat == "sans_objet" and o["id"] in declarees else None}
    return res
