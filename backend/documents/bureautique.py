"""DOCX et XLSX, lus dans l'archive avec un analyseur XML sans entités. Macros, liens et objets joints sont signalés, jamais ouverts."""
from __future__ import annotations

import io
import posixpath
import re
import zipfile
from pathlib import Path

from .extraction import MAX_UNITES, Extraction, UniteExtraite, _colonne, borner, lecteur
from .isolement import Douteux, Mo

MAX_ENTREES = 5000
MAX_DECOMPRESSE = 300 * Mo
MAX_PART = 150 * Mo
MAX_RATIO = 200
MAX_CELLULES = 100_000


class Archive:
    """Archive contrôlée avant lecture, puis lue avec un plafond réel : l'en-tête d'un zip peut mentir sur les tailles."""

    def __init__(self, chemin: Path):
        try:
            self.z = zipfile.ZipFile(chemin)
        except (zipfile.BadZipFile, OSError, ValueError, NotImplementedError):
            raise Douteux("Archive endommagée.") from None
        infos = self.z.infolist()
        if len(infos) > MAX_ENTREES:
            raise Douteux(f"Archive de {len(infos)} entrées, au-delà de la limite de {MAX_ENTREES}.")
        self.noms = set()
        for i in infos:
            n = i.filename.replace("\\", "/")
            if n.startswith("/") or ":" in n.split("/")[0] or ".." in n.split("/"):
                raise Douteux("Archive contenant un chemin qui sort de son dossier.")
            if (i.external_attr >> 16) & 0o170000 == 0o120000:
                raise Douteux("Archive contenant un lien symbolique.")
            if n in self.noms:
                raise Douteux("Archive contenant deux entrées de même nom.")
            if i.flag_bits & 1:
                raise Douteux("Archive chiffrée.")
            if i.file_size > Mo and i.file_size > MAX_RATIO * max(i.compress_size, 1):
                raise Douteux("Taux de compression anormal : archive piégée probable.")
            self.noms.add(n)
        if sum(i.file_size for i in infos) > MAX_DECOMPRESSE:
            raise Douteux("Contenu décompressé au-delà de la limite.")

    def lire(self, nom: str) -> bytes:
        try:
            with self.z.open(nom) as f:
                d = f.read(MAX_PART + 1)
        except (zipfile.BadZipFile, KeyError, OSError, EOFError):
            raise Douteux("Archive endommagée.") from None
        if len(d) > MAX_PART:
            raise Douteux("Contenu décompressé au-delà de la limite.")
        return d

    def xml(self, nom: str):
        from defusedxml import ElementTree
        from defusedxml.common import DefusedXmlException
        try:
            return ElementTree.fromstring(self.lire(nom), forbid_dtd=True)
        except DefusedXmlException:
            raise Douteux("XML hostile : définition de type ou entité dans le document.") from None
        except ElementTree.ParseError:
            raise Douteux("XML mal formé dans le document.") from None

    def signaler(self) -> list[str]:
        r = []
        if any(n.lower().endswith("vbaproject.bin") or "/activex/" in n.lower() for n in self.noms):
            r.append("Macros ou contrôles actifs présents : jamais lus ni exécutés.")
        if any("/embeddings/" in n.lower() for n in self.noms):
            r.append("Objets joints présents dans le document : non ouverts.")
        externes = sum(len(re.findall(rb'TargetMode\s*=\s*["\']External["\']', self.lire(n))) for n in self.noms if n.endswith(".rels"))
        if externes:
            r.append(f"{externes} lien(s) externe(s) dans le document : jamais suivis.")
        return r

    def proprietes(self) -> dict:
        if "docProps/core.xml" not in self.noms:
            return {}
        return {e.tag.split("}")[-1]: (e.text or "")[:300] for e in self.xml("docProps/core.xml") if (e.text or "").strip()}


W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _paragraphe(p) -> tuple[str, dict]:
    """Texte visible d'un paragraphe : insertions suivies comprises, suppressions suivies mises à part."""
    texte, geo = [], {}

    def note(cle, t):
        if t:
            geo[cle] = geo.get(cle, "") + t

    def marcher(e, supprime, insere, masque):
        for x in e:
            t = x.tag
            if t in (W + "del", W + "moveFrom"):
                marcher(x, True, insere, masque)
            elif t in (W + "ins", W + "moveTo"):
                marcher(x, supprime, True, masque)
            elif t == W + "r":
                rpr = x.find(W + "rPr")
                v = rpr.find(W + "vanish") if rpr is not None else None
                marcher(x, supprime, insere, v is not None and v.get(W + "val") not in ("0", "false"))
            elif t in (W + "t", W + "delText", W + "instrText"):
                if t == W + "instrText":
                    note("champ", x.text or "")
                elif supprime or t == W + "delText":
                    note("supprime", x.text or "")
                else:
                    texte.append(x.text or "")
                    if insere:
                        note("insere", x.text or "")
                    if masque:
                        note("masque", x.text or "")
            elif t in (W + "tab", W + "br", W + "cr"):
                texte.append("\t" if t == W + "tab" else "\n")
            elif t == W + "commentReference":
                geo.setdefault("commentaires", []).append(x.get(W + "id"))
            elif t not in (W + "pPr", W + "rPr", W + "p", W + "tbl"):
                marcher(x, supprime, insere, masque)
    marcher(p, False, False, False)
    return "".join(texte).strip(), geo


@lecteur("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/vnd.ms-word.document.macroenabled.12")
def docx(chemin: Path) -> Extraction:
    a = Archive(chemin)
    if "word/document.xml" not in a.noms:
        raise Douteux("Document Word sans corps de texte.")
    avert, unites, ancres = a.signaler(), [], {}
    corps = a.xml("word/document.xml").find(W + "body")
    n = {"paragraphe": 0, "cellule": 0, "tableau": 0}

    def paragraphe(p):
        t, geo = _paragraphe(p)
        n["paragraphe"] += 1
        rep = f"par{n['paragraphe']}"
        for c in geo.get("commentaires", []):
            ancres[c] = rep
        if t or geo:
            unites.append(UniteExtraite("paragraphe", n["paragraphe"], rep, t, geometrie=geo))

    def tableau(tbl):
        n["tableau"] += 1
        k = n["tableau"]
        for li, tr in enumerate(tbl.iter(W + "tr"), 1):
            col = 0
            for tc in tr.findall(W + "tc"):
                col += 1
                morceaux, geo = [], {"tableau": k, "ligne": li, "colonne": col}
                for p in tc.iter(W + "p"):
                    t, g = _paragraphe(p)
                    morceaux.append(t)
                    for c in g.get("commentaires", []):
                        ancres[c] = f"tab{k}!{_colonne(col)}{li}"
                    geo |= {c: geo.get(c, "") + v for c, v in g.items() if isinstance(v, str)}
                n["cellule"] += 1
                t = "\n".join(x for x in morceaux if x)
                if t or len(geo) > 3:
                    unites.append(UniteExtraite("cellule", n["cellule"], f"tab{k}!{_colonne(col)}{li}", t, geometrie=geo))

    def blocs(e):
        for x in e:
            if x.tag == W + "p":
                paragraphe(x)
                for boite in x.iter(W + "txbxContent"):
                    blocs(boite)
            elif x.tag == W + "tbl":
                tableau(x)
            elif x.tag in (W + "sdt", W + "sdtContent"):
                blocs(x)
    if corps is not None:
        blocs(corps)
    for nom, type_, prefixe in (("word/comments.xml", "commentaire", "com"), ("word/footnotes.xml", "note", "note"), ("word/endnotes.xml", "note", "fin")):
        if nom not in a.noms:
            continue
        deja = sum(u.type == type_ for u in unites)
        for i, c in enumerate((x for x in a.xml(nom) if x.get(W + "type") in (None, "normal")), 1):
            t = "\n".join(x for x in (_paragraphe(p)[0] for p in c.iter(W + "p")) if x)
            geo = {"auteur": c.get(W + "author"), "date": c.get(W + "date"), "ancre": ancres.get(c.get(W + "id"))} if type_ == "commentaire" else {}
            unites.append(UniteExtraite(type_, deja + i, f"{prefixe}{i}", t, geometrie={k: v for k, v in geo.items() if v}))
    for nom in sorted(x for x in a.noms if re.fullmatch(r"word/(header|footer)\d*\.xml", x)):
        t = "\n".join(x for x in (_paragraphe(p)[0] for p in a.xml(nom).iter(W + "p")) if x)
        if t:
            n["paragraphe"] += 1
            genre = "entête" if "header" in nom else "pied"
            unites.append(UniteExtraite("paragraphe", n["paragraphe"], f"{genre}{re.sub(r'[^0-9]', '', nom) or 1}", t, geometrie={"zone": genre}))
    for cle, mot in (("supprime", "suppressions suivies"), ("insere", "insertions suivies"), ("masque", "texte masqué")):
        rs = [u.repere for u in unites if cle in u.geometrie]
        if rs:
            avert.append(f"Document avec {mot} : {', '.join(rs[:10])}{'…' if len(rs) > 10 else ''}.")
    com = sum(u.type == "commentaire" for u in unites)
    if com:
        avert.append(f"{com} commentaire(s) dans la marge, gardés à part du texte.")
    total = len(unites)
    unites = unites[:MAX_UNITES]
    partiel = borner(unites, total, avert)
    return Extraction("document", unites, ("partiel" if partiel else "pret") if any(u.texte for u in unites) else "illisible",
                      _compter(unites), {"declare": a.proprietes(), "tableaux": n["tableau"]}, avert)


def _compter(unites) -> dict[str, int]:
    r: dict[str, int] = {}
    for u in unites:
        r[u.type] = r.get(u.type, 0) + 1
    return r


@lecteur("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.ms-excel.sheet.macroenabled.12")
def xlsx(chemin: Path) -> Extraction:
    import datetime as dt

    import openpyxl
    a = Archive(chemin)
    for nom in a.noms:
        # openpyxl relit l'archive : chaque partie XML passe d'abord par le contrôle des entités.
        if nom.endswith((".xml", ".rels")) and (b"<!DOCTYPE" in (d := a.lire(nom)) or b"<!ENTITY" in d):
            raise Douteux("XML hostile : définition de type ou entité dans le classeur.")
    avert = a.signaler()
    octets = io.BytesIO(chemin.read_bytes())
    try:
        classeur = openpyxl.load_workbook(octets, read_only=True, data_only=False, keep_links=False)
        valeurs = openpyxl.load_workbook(octets, read_only=True, data_only=True, keep_links=False)
    except Exception:  # noqa: BLE001 - toute structure refusée par la bibliothèque est douteuse
        raise Douteux("Classeur endommagé ou mal formé.") from None
    unites, feuilles, total, formules = [], [], 0, []

    def ecrire(v) -> str:
        if isinstance(v, bool):
            return "VRAI" if v else "FAUX"
        if isinstance(v, dt.datetime) and v.time() == dt.time(0):
            return v.date().isoformat()
        return v.isoformat(sep=" ") if isinstance(v, dt.datetime) else v.isoformat() if isinstance(v, (dt.date, dt.time)) else str(v)

    for f in classeur.worksheets:
        feuilles.append({"nom": f.title, "etat": {"visible": "visible"}.get(f.sheet_state, "masquée")})
        cellules = {}
        for ligne in f.iter_rows():
            for c in ligne:
                if c.value is None or (isinstance(c.value, str) and not c.value.strip()):
                    continue
                total += 1
                if total > MAX_CELLULES:
                    continue
                v, geo = c.value, {"feuille": f.title, "ligne": c.row, "colonne": c.column}
                u = UniteExtraite("cellule", total, f"{f.title}!{c.coordinate}", geometrie=geo)
                if c.data_type == "f":
                    v = getattr(v, "text", None) or (v if isinstance(v, str) else "formule non lue")
                    geo["formule"], cellules[(c.row, c.column)] = True, u
                    formules.append(u.repere)
                elif c.number_format and c.number_format != "General":
                    geo["format"] = c.number_format[:60]
                u.texte = ecrire(v)
                unites.append(u)
        if cellules:
            for ligne in valeurs[f.title].iter_rows():
                for c in ligne:
                    if c.value is not None and (u := cellules.get((c.row, c.column))):
                        u.geometrie["valeur_en_cache"] = ecrire(c.value)[:500]
    if formules:
        avert.append(f"{len(formules)} formule(s) gardée(s) comme texte, jamais calculée(s). La dernière valeur enregistrée par le tableur est indiquée à part.")
    masquees = [x["nom"] for x in feuilles if x["etat"] == "masquée"]
    if masquees:
        avert.append(f"Feuille(s) masquée(s) : {', '.join(masquees[:10])}.")
    k = 0
    for nom in sorted(x for x in a.noms if re.fullmatch(r"xl/(.*/)?comments?\d*\.xml", x)):
        for c in a.xml(nom).iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}comment"):
            k += 1
            t = "".join(x.text or "" for x in c.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))
            unites.append(UniteExtraite("commentaire", k, f"com{k}", t.strip(), geometrie={"cellule": c.get("ref"), "partie": posixpath.basename(nom)}))
    if k:
        avert.append(f"{k} commentaire(s) de cellule, gardés à part.")
    partiel = total > MAX_CELLULES
    if partiel:
        avert.append(f"Lecture arrêtée à {MAX_CELLULES} cellules sur {total}.")
    partiel |= borner(unites, len(unites), avert)
    attendu = _compter(unites) | ({"cellule": total} if total else {})
    return Extraction("classeur", unites, ("partiel" if partiel else "pret") if unites else "illisible", attendu,
                      {"feuilles": feuilles, "declare": a.proprietes()}, avert)
