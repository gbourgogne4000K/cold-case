#!/usr/bin/env python3
"""Protège les noms d'un dossier avant que Claude le lise : python3 prompts/coder_dossier.py affaires/mon-affaire

La même commande sert à chaque étape ; elle dit où l'on en est. Tout reste sur le poste. Ce qu'elle affiche ne contient que des nombres :
ni nom, ni passage, ni nom de fichier, parce que Claude lit cet affichage.

Dans le dossier :
  prive/NOMS-A-PROTEGER.csv   la liste à relire par la personne, jamais par Claude
  prive/FICHIERS.csv          quel fichier porte quel numéro, et ceux qui n'ont pas pu être copiés
  a-lire/                     la copie codée, seule lue par Claude

Avec --rapport : écrit prive/RAPPORT-AVEC-LES-NOMS.md, le rapport où les noms ont remplacé les codes.
"""
import csv
import io
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.agents import reperage  # bibliothèque standard seulement

LISTE, FICHIERS = "NOMS-A-PROTEGER.csv", "FICHIERS.csv"
ENTETE = ["N°", "Terme trouvé", "Code (ou non)", "Passage", "Document", "Nombre de fois"]
RELU = "LISTE RELUE ?"
PROPRES = {"CADRAGE.md", "RAPPORT.md", "RECHERCHES.csv", "NON-OBTENUS.md"}   # écrits par Claude ou par les commandes
CODE = re.compile(r"[A-Z]{1,5}-\d{1,4}")
PAGE_VIDE = 20   # caractères : en dessous, la page est sans doute une image


class NonLisible(Exception):
    """Motif général, sans nom de fichier ni contenu."""


# --- Lire le texte d'un document ---------------------------------------------------------------------

def _xml(z: zipfile.ZipFile, nom: str):
    if z.getinfo(nom).file_size > 100_000_000:
        raise NonLisible("document trop gros")
    d = z.read(nom)
    if b"<!DOCTYPE" in d or b"<!ENTITY" in d:
        raise NonLisible("document inhabituel")
    return ElementTree.fromstring(d)


def _nom(e) -> str:
    return e.tag.rsplit("}", 1)[-1]


def lire_docx(f: Path) -> str:
    with zipfile.ZipFile(f) as z:
        res = []
        for n in sorted(z.namelist(), key=lambda n: (n != "word/document.xml", n)):
            if re.fullmatch(r"word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml", n):
                for p in _xml(z, n).iter():
                    if _nom(p) == "p":
                        res.append("".join((x.text or "") if _nom(x) in ("t", "delText") else "\t" if _nom(x) == "tab" else "\n" if _nom(x) == "br" else "" for x in p.iter()))
        if any(n.startswith("word/media/") for n in z.namelist()):
            res.append("[Ce document contient des images, non copiées.]")
    return "\n".join(res)


def lire_xlsx(f: Path) -> str:
    with zipfile.ZipFile(f) as z:
        noms = z.namelist()
        communes = ["".join(t.text or "" for t in si.iter() if _nom(t) == "t") for si in _xml(z, "xl/sharedStrings.xml") if _nom(si) == "si"] if "xl/sharedStrings.xml" in noms else []
        res = []
        for i, n in enumerate(sorted(n for n in noms if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)), 1):
            res.append(f"=== feuille {i} ===")
            for r in _xml(z, n).iter():
                if _nom(r) != "row":
                    continue
                cellules = []
                for c in r:
                    v = "".join(x.text or "" for x in c.iter() if _nom(x) in ("v", "t"))
                    cellules.append(communes[int(v)] if c.get("t") == "s" and v else v)
                res.append(" | ".join(cellules))
    return "\n".join(res)


def lire_pdf(f: Path) -> str:
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(f.resolve()), "-"], capture_output=True, timeout=300, check=False)
        if r.returncode:
            raise NonLisible("pdf illisible ou protégé")
        pages = r.stdout.decode("utf-8", "replace").split("\f")[:-1]
    else:
        try:
            from pypdf import PdfReader
        except ImportError:
            raise NonLisible("aucun lecteur de pdf sur ce poste") from None
        pages = [p.extract_text() or "" for p in PdfReader(f).pages]
    vides = [len(p.strip()) < PAGE_VIDE for p in pages]
    if all(vides):
        raise NonLisible("pdf sans texte, sans doute un scan")
    return "\n".join(f"=== page {i} du fichier ===\n" + ("[Page sans texte, non copiée.]" if v else p) for i, (p, v) in enumerate(zip(pages, vides, strict=True), 1))


def lire_texte(f: Path) -> str:
    d = f.read_bytes()
    if d[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return d.decode("utf-16")
    if b"\x00" in d:
        raise NonLisible("format non pris en charge")
    try:
        return d.decode("utf-8-sig")
    except UnicodeDecodeError:
        return d.decode("cp1252", "replace")


LECTEURS = {".txt": lire_texte, ".md": lire_texte, ".csv": lire_texte, ".docx": lire_docx, ".xlsx": lire_xlsx, ".pdf": lire_pdf}
IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".gif", ".webp", ".heic", ".bmp"}


def lire(f: Path) -> str:
    try:
        if f.suffix.lower() in IMAGES:
            raise NonLisible("image ou scan")
        if f.suffix.lower() not in LECTEURS:
            raise NonLisible("format non pris en charge")
        t = LECTEURS[f.suffix.lower()](f)
    except NonLisible:
        raise
    except Exception:   # noqa: BLE001 - le message d'origine pourrait citer le fichier ou son contenu
        raise NonLisible("document endommagé") from None
    if not t.strip():
        raise NonLisible("document sans texte")
    return t


# --- Le dossier ----------------------------------------------------------------------------------------

def est_public(racine: Path) -> bool:
    """Confidentiel par défaut. « Confidentiel : non » dans CADRAGE.md, ou un dossier réuni par /preparer, disent le contraire."""
    c = racine / "CADRAGE.md"
    m = re.search(r"^\W*confidentiel\W*(oui|non)\b", lire_texte(c), re.IGNORECASE | re.MULTILINE) if c.is_file() else None
    return m[1].lower() == "non" if m else (racine / "RECHERCHES.csv").is_file()


def ecrire_csv(f: Path, lignes: list[list]) -> None:
    tampon = io.StringIO()
    csv.writer(tampon, delimiter=";", quoting=csv.QUOTE_ALL, lineterminator="\r\n").writerows(lignes)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(tampon.getvalue(), encoding="utf-8-sig", newline="")
    tmp.replace(f)


def lire_csv(f: Path) -> list[list[str]]:
    if not f.is_file():
        return []
    t = lire_texte(f)
    tete = t.split("\n", 1)[0]
    return [[x.strip() for x in r] for r in csv.reader(io.StringIO(t, newline=""), delimiter=max(";,\t", key=tete.count)) if any(x.strip() for x in r)]


def documents(racine: Path, public: bool) -> list[Path]:
    """Tous les documents du dossier. Dans un dossier public, seulement ceux que l'inventaire ne connaît pas : la personne les a ajoutés."""
    fs = [f for f in sorted(racine.rglob("*")) if f.is_file() and not f.is_symlink() and not any(p.startswith(".") for p in f.relative_to(racine).parts)
          and f.relative_to(racine).parts[0] not in {"prive", "a-lire", "analyse", "a-reserver"} and not (f.parent == racine and f.name in PROPRES)]
    if not public:
        return fs
    inventaire = lire_csv(racine / "INVENTAIRE.csv")
    connus = {Path(x.replace("\\", "/")).name for r in inventaire for x in r}
    return [f for f in fs if f.name not in connus and f != racine / "INVENTAIRE.csv"]


def numeroter(racine: Path, fs: list[Path]) -> dict[str, str]:
    """Un numéro par document, gardé d'une fois à l'autre : le nom d'un fichier peut contenir un nom de personne."""
    n = {r[1]: r[0] for r in lire_csv(racine / "prive" / FICHIERS)[1:] if len(r) > 1}
    suivant = max((int(x) for x in n.values() if x.isdigit()), default=0) + 1
    for f in fs:
        if (c := str(f.relative_to(racine))) not in n:
            n[c], suivant = f"{suivant:04d}", suivant + 1
    return n


def lire_liste(prive: Path) -> tuple[dict[str, str], dict[str, str], int, bool]:
    """(terme → code, termes écartés → forme réduite, lignes sans réponse claire, relue). Les termes viennent du fichier interne, retrouvés par leur numéro : un tableur abîme les téléphones."""
    memoire = prive / "termes.json"
    connus: dict[str, str] = json.loads(memoire.read_text(encoding="utf-8")) if memoire.is_file() else {}
    codes, ecartes, floues, relue, vus = {}, {}, 0, False, set()
    for r in lire_csv(prive / LISTE)[1:]:
        num, terme, rep = (r + ["", "", ""])[:3]
        if RELU in (num, terme):
            relue = rep.lower().startswith("o")
            continue
        vus.add(num)
        terme, rep = connus.get(num) or terme, rep.upper().replace(" ", "")
        if not reperage.reduire(terme):
            continue
        if CODE.fullmatch(rep):
            codes[terme] = rep
        elif rep in ("NON", "N"):
            ecartes[terme] = reperage.reduire(terme)
        else:
            floues += 1
    if connus:
        floues += len(set(connus) - vus)   # une ligne effacée n'est pas une réponse
    return codes, ecartes, floues, relue


def ecrire_liste(prive: Path, termes: list[reperage.Terme]) -> None:
    """Ajoute des termes à la liste sans toucher aux réponses déjà données, et la remet à relire."""
    memoire = prive / "termes.json"
    connus = json.loads(memoire.read_text(encoding="utf-8")) if memoire.is_file() else {}
    anciennes = [r for r in lire_csv(prive / LISTE)[1:] if RELU not in r[:2]]
    codes, _, _, _ = lire_liste(prive)
    propositions = reperage.proposer([(t.affiche, t.genre) for t in termes], list(codes.items()))
    n = max((int(x) for x in connus), default=0)
    nouvelles = []
    for t in termes:
        n += 1
        connus[str(n)] = t.affiche
        nouvelles.append([n, t.affiche, propositions[t.affiche], t.passages[0]["extrait"], t.passages[0]["ref"], t.nombre])
    memoire.write_text(json.dumps(connus, ensure_ascii=False, indent=1), encoding="utf-8")
    ecrire_csv(prive / LISTE, [ENTETE, ["", RELU, "non", "Quand tout est relu, remplacez « non » par « oui » dans cette case, puis enregistrez.", "", ""], *nouvelles, *anciennes])


def coder(racine: Path) -> tuple[int, str]:
    """Une étape. Rend (état, message) : 0 la copie est prête, 3 la personne doit relire la liste."""
    public = est_public(racine)
    fs = documents(racine, public)
    if public and not fs:
        return 0, "Dossier de documents publics : lisez pieces/ et INVENTAIRE.csv directement."
    if not fs:
        return 1, "Aucun document dans ce dossier."
    prive = racine / "prive"
    prive.mkdir(exist_ok=True)
    numeros, textes, refuses = numeroter(racine, fs), {}, {}
    for f in fs:
        c = str(f.relative_to(racine))
        try:
            textes[c] = lire(f)
        except NonLisible as e:
            refuses[c] = str(e)
    ecrire_csv(prive / FICHIERS, [["Numéro", "Document", "État"], *([numeros[c], c, f"non copié : {refuses[c]}" if c in refuses else "copié" if c in textes else "absent"] for c in sorted(numeros, key=numeros.get))])
    motifs = {m: list(refuses.values()).count(m) for m in sorted(set(refuses.values()))}
    bilan = "" if not refuses else f"\n{len(refuses)} document(s) non copié(s) : " + ", ".join(f"{n} {m}" for m, n in motifs.items()) + ". Leurs numéros : " + ", ".join(sorted(numeros[c] for c in refuses)) + "."

    codes, ecartes, floues, relue = lire_liste(prive)
    ids = sorted(codes.items(), key=lambda x: (-len(x[0]), x))
    copies = {c: reperage.remplacer(t, ids)[0] for c, t in textes.items()}
    restes = reperage.reperer([(f"{c}, ligne {i}", x) for c, t in copies.items() for i, x in enumerate(t.split("\n"), 1)], ecartes.values(), codes)
    attente = f"Ouvrez prive/{LISTE} : c'est à la personne de la relire."
    if floues:
        vider(racine)
        return 3, f"{floues} ligne(s) sans réponse claire ou effacée(s) dans la liste : un code ou « non » est attendu. {attente}{bilan}"
    if restes:
        vider(racine)
        ecrire_liste(prive, restes)
        return 3, f"{len(restes)} terme(s) à relire, dans {len(textes)} document(s). {attente}{bilan}"
    if not relue:
        vider(racine)
        if not (prive / LISTE).is_file():
            ecrire_liste(prive, [])
        return 3, f"La liste n'est pas encore marquée comme relue. {attente}{bilan}"
    vider(racine)
    sortie = racine / "a-lire"
    sortie.mkdir()
    for c, t in copies.items():
        (sortie / f"{numeros[c]}.txt").write_text(t, encoding="utf-8")
    return 0, f"Copie codée prête : {len(copies)} document(s) dans a-lire/, {len(set(codes.values()))} code(s). Lisez seulement a-lire/{' et les pièces publiques de pieces/ inscrites à l’inventaire' if public else ''}.{bilan}"


def vider(racine: Path) -> None:
    """Une copie dépassée ne reste pas lisible. Seuls les fichiers numérotés écrits ici sont retirés."""
    d = racine / "a-lire"
    if d.is_dir():
        for f in d.iterdir():
            if re.fullmatch(r"\d{4}\.txt", f.name):
                f.unlink()
        if any(d.iterdir()):
            raise SystemExit("Le dossier a-lire/ contient autre chose que la copie codée. Renommez-le, puis recommencez.")
        d.rmdir()


def retablir(racine: Path) -> tuple[int, str]:
    """Le rapport avec les vrais noms, pour la personne seulement."""
    r = racine / "RAPPORT.md"
    if not r.is_file():
        return 1, "RAPPORT.md n'existe pas encore."
    formes: dict[str, str] = {}
    for terme, code in lire_liste(racine / "prive")[0].items():
        if len(reperage.reduire(terme).split()) > len(reperage.reduire(formes.get(code, "")).split()):
            formes[code] = terme
    t = re.sub(r"(?<![\w-])[A-Z]{1,5}-\d{1,4}(?!\w)", lambda m: formes.get(m[0], m[0]), r.read_text(encoding="utf-8"))
    (racine / "prive" / "RAPPORT-AVEC-LES-NOMS.md").write_text(t, encoding="utf-8")
    return 0, "Rapport avec les noms écrit dans prive/RAPPORT-AVEC-LES-NOMS.md. Il est pour la personne : ne l'ouvrez pas."


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "--rapport"]
    if len(a) != 1 or not Path(a[0]).is_dir():
        raise SystemExit(__doc__)
    try:
        etat, message = (retablir if "--rapport" in sys.argv else coder)(Path(a[0]))
    except Exception as e:   # noqa: BLE001 - une trace technique montrerait des noms de fichiers
        raise SystemExit(f"Le codage a échoué ({type(e).__name__}). Rien n'est à lire.") from None
    print(message)
    raise SystemExit(etat)
