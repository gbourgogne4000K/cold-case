"""Le script local de /etudier : Claude lit son affichage et la copie codée, jamais un nom. Données inventées."""
import csv
import io
import subprocess
import sys
from pathlib import Path

import pytest

from prompts.coder_dossier import lire_csv

SCRIPT = Path(__file__).resolve().parents[2] / "prompts" / "coder_dossier.py"
NOMS = ["Trevalec", "Yannig", "Delcroze", "06 00 11 22 33"]


def lancer(d, *o):
    r = subprocess.run([sys.executable, "-I", "-S", str(SCRIPT), str(d), *o], capture_output=True, text=True, check=False)   # -S : aucune bibliothèque installée n'est à portée
    affiche = r.stdout + r.stderr
    assert not any(n.lower() in affiche.lower() for n in [*NOMS, "audition", "photo-de"]), affiche
    return r.returncode, affiche


def liste(d):
    return [(r + [""] * 3)[:6] for r in lire_csv(d / "prive/NOMS-A-PROTEGER.csv")]


def rendre(d, lignes):
    """Comme un tableur : autre séparateur, téléphone abîmé, ancien encodage."""
    t = io.StringIO()
    csv.writer(t, delimiter=",").writerows([[x.replace("06 00 11 22 33", "600112233") for x in r] for r in lignes])
    (d / "prive/NOMS-A-PROTEGER.csv").write_text(t.getvalue(), encoding="cp1252")


def relire(d, reponses=None):
    rendre(d, [[*r[:2], "oui" if r[1] == "LISTE RELUE ?" else (reponses or {}).get(r[1], r[2]), *r[3:]] for r in liste(d)])


@pytest.fixture
def dossier(tmp_path):
    import docx
    import openpyxl
    d = tmp_path / "affaire"
    (d / "sous").mkdir(parents=True)
    (d / "audition-trevalec.txt").write_text("Yannig Trevalec a vu la barque.\nTrevalec appelle le 06 00 11 22 33.\nLe chien Filou aboie.\n", encoding="cp1252")
    x = docx.Document()
    x.add_paragraph("Hier, Mathurin Delcroze était au port.")
    x.save(d / "sous" / "audition.docx")
    w = openpyxl.Workbook()
    w.active.append(["Appelant", "Yannig Trevalec"])
    w.save(d / "relevé.xlsx")
    (d / "photo-de-delcroze.jpg").write_bytes(b"\xff\xd8\xff")
    return d


def test_de_la_liste_a_la_copie_codee(dossier):
    d = dossier
    etat, m = lancer(d)
    assert etat == 3 and "à relire" in m and "1 document(s) non copié(s) : 1 image ou scan" in m and not (d / "a-lire").exists()
    codes = {r[1]: r[2] for r in liste(d)[2:]}
    assert codes["Yannig Trevalec"] == codes["Trevalec"] and codes["06 00 11 22 33"] == "T-01" and "Filou" in codes
    assert lancer(d)[0] == 3 and not (d / "a-lire").exists()   # Claude ne passe pas sans la relecture
    relire(d, {"Filou": "non", "Appelant": "non"})
    etat, m = lancer(d)
    assert etat == 0 and "3 document(s)" in m, m
    lu = {f.name: f.read_text(encoding="utf-8") for f in (d / "a-lire").iterdir()}
    tout = "\n".join([*lu, *lu.values()])
    assert len(lu) == 3 and all(n.removesuffix(".txt").isdigit() for n in lu) and not any(n in tout for n in NOMS) and "Filou" in tout and "était au port" in tout and "Appelant" in tout
    c = codes["Trevalec"]
    assert f"{c} a vu la barque.\n{c} appelle le T-01." in tout
    assert any("photo-de-delcroze.jpg" in r and "non copié" in r for r in (d / "prive/FICHIERS.csv").read_text(encoding="utf-8-sig").splitlines())

    (d / "RAPPORT.md").write_text(f"{c} était au port.", encoding="utf-8")
    assert lancer(d, "--rapport")[0] == 0 and "Yannig Trevalec était au port." in (d / "prive/RAPPORT-AVEC-LES-NOMS.md").read_text(encoding="utf-8")

    (d / "ajout.txt").write_text("Avec Bixente Etcheverry et Trevalec.", encoding="utf-8")   # un nouveau nom bloque de nouveau
    etat, m = lancer(d)
    assert etat == 3 and "1 terme(s) à relire" in m and not (d / "a-lire").exists() and {"Filou", "Bixente Etcheverry"} <= {r[1] for r in liste(d)}
    relire(d)
    assert lancer(d)[0] == 0 and len(list((d / "a-lire").iterdir())) == 4


def test_ajout_a_la_main_et_ligne_effacee(dossier):
    d = dossier
    lancer(d)
    rendre(d, [*([*r[:2], "oui" if r[1] == "LISTE RELUE ?" else r[2], *r[3:]] for r in liste(d)), ["", "barque", "P-50"]])
    assert lancer(d)[0] == 0 and "a vu la P-50" in "".join(f.read_text(encoding="utf-8") for f in (d / "a-lire").iterdir())
    rendre(d, [r for r in liste(d) if r[1] != "Filou"])
    assert lancer(d)[0] == 3 and not (d / "a-lire").exists()


def test_dossier_public_et_document_ajoute(tmp_path):
    d = tmp_path / "vol"
    (d / "pieces").mkdir(parents=True)
    (d / "pieces/0001_1911_journal_vol.txt").write_text("Vincenzo Peruggia", encoding="utf-8")
    (d / "RECHERCHES.csv").write_text("date", encoding="utf-8")
    (d / "INVENTAIRE.csv").write_text('"numero";"fichier"\n"0001";"pieces/0001_1911_journal_vol.txt"\n', encoding="utf-8")
    etat, m = lancer(d)
    assert etat == 0 and "publics" in m and not (d / "prive").exists()
    (d / "ma-note.txt").write_text("Vu par Trevalec.", encoding="utf-8")
    assert lancer(d)[0] == 3 and [r[1] for r in liste(d)[2:]] == ["Trevalec"]
    (d / "CADRAGE.md").write_text("Question ?\n\nConfidentiel : oui\n", encoding="utf-8")
    assert lancer(d)[0] == 3 and "Vincenzo Peruggia" in {r[1] for r in liste(d)}


def test_document_casse_sans_trace_technique(tmp_path):
    (tmp_path / "audition.docx").write_bytes(b"PK cass")
    (tmp_path / "scan.pdf").write_bytes(b"%PDF-1.4 rien")
    (tmp_path / "a.txt").write_text("La barque part.", encoding="utf-8")
    etat, m = lancer(tmp_path)
    assert etat == 3 and "2 document(s) non copié(s)" in m
    relire(tmp_path)
    assert lancer(tmp_path)[0] == 0 and [f.name for f in (tmp_path / "a-lire").iterdir()] == ["0001.txt"]
