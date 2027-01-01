"""Chaque format rend des unités localisables. Les fichiers hostiles finissent en quarantaine avec un motif."""
import hashlib
import io
import struct
import zlib

import pytest

from backend.documents.isolement import Bornes, Douteux, isoler

from . import fabrique as fab


def unites(c, source="S001", **kw):
    return c.get(f"/sources/{source}/units", params={"limite": 500, **kw})["unites"]


def avertissements(c, source="S001"):
    return " ".join(c.get(f"/sources/{source}")["meta"]["avertissements"])


def quarantaine(c, nom, octets, motif):
    r = c.importer(nom, octets)
    assert r["etat"] == "quarantaine", r
    assert motif in " ".join(r["avertissements"])
    c.get(f"/sources/{r['source']}", statut=404)
    assert r["source"] not in [s["code"] for s in c.get("/sources")["sources"]]
    h = c.get("/hors-circuit")["pieces"]
    assert [x["sha256"] for x in h if x["code"] == r["source"]] == [hashlib.sha256(octets).hexdigest()]


def test_csv_garde_les_caracteres_recus(client):
    client.importer("releve.csv", 'Nom;Valeur;Note\nÉlan;007;"deux\nlignes"\n;1,80;=A1+1\n'.encode())
    u = unites(client)
    assert [x["repere"] for x in u] == ["l1", "l2", "l4"]
    assert u[1]["texte"] == "Élan | 007 | deux\nlignes"
    col, a, b = u[2]["geometrie"]["cellules"][1]
    assert (col, u[2]["texte"][a:b]) == ("B", "1,80")
    assert "jamais calculées" in avertissements(client)
    # Une cellule se cite par son intervalle.
    r = client.post("/sources/S001/spans", {"ref": f"S001@1:l4[{a}:{b}]"})
    assert r["texte"] == "1,80"


def test_tsv_et_encodage_ancien(client):
    client.importer("a.tsv", "lieu\theure\ngrève\t7 h\n".encode("cp1252"))
    assert unites(client)[1]["texte"] == "grève | 7 h"
    assert "Windows-1252" in avertissements(client)


def test_caractere_nul_et_ligne_demesuree(client):
    client.importer("n.txt", b"avant\n" + b"m" * 250_000 + b" fin\n")
    s = client.get("/sources/S001")
    assert s["etat"] == "partiel" and "200000 premiers" in " ".join(s["meta"]["avertissements"])
    assert client.importer("b.txt", b"a\x00b")["etat"] == "non_reconnu"


def test_pdf_natif_mots_rotation_page_imprimee(client):
    r = client.importer("dossier.pdf", fab.pdf(["Le registre ferme\nà 21 h 07\n12", "Seconde page", None], rotation={2: 90}))
    assert r["etat"] == "pret"
    p1, p2, p3 = unites(client)
    assert [p["repere"] for p in (p1, p2, p3)] == ["p1", "p2", "p3"] and p1["type"] == "page"
    assert "21 h 07" in p1["texte"] and p1["geometrie"]["imprimee"] == "12" and p1["geometrie"]["imprimee_par"] == "ligne isolée"
    a, b, x0, y0, x1, y1 = next(m for m in p1["geometrie"]["mots"] if p1["texte"][m[0]:m[1]] == "registre")
    # « registre » est sur la première ligne, tracée à 250 points du bas sur 300 : donc vers 50 du haut.
    assert 50 < x0 < x1 < 110 and 38 < y0 < y1 < 54
    assert p2["geometrie"]["rotation"] == 90 and (p2["geometrie"]["largeur"], p2["geometrie"]["hauteur"]) == (400, 300)
    m = p2["geometrie"]["mots"][0]
    # Après un quart de tour horaire, la ligne se lit de haut en bas, près du bord droit.
    assert m[2] > 200 and m[5] - m[3] > m[4] - m[2]
    assert p3["geometrie"]["blanche"] and client.get("/sources/S001")["meta"]["pages_fichier"] == 3


@pytest.mark.parametrize("rot", [0, 90, 180, 270])
def test_rectangles_de_mots_tombent_sur_l_encre(client, rot):
    """Contrôle indépendant : l'image rendue de la page a de l'encre dans chaque rectangle, et nulle part ailleurs."""
    from PIL import Image, ImageChops
    client.importer("r.pdf", fab.pdf(["Haut gauche\nsuite du texte"], rotation={1: rot}))
    u = unites(client)[0]
    r = client.http.get(client.url("/sources/S001/pages/1/image"), params={"ppp": 144})
    assert r.headers["content-type"] == "image/png"
    im = ImageChops.invert(Image.open(io.BytesIO(r.content)).convert("L")).point(lambda v: 255 if v > 60 else 0)
    for _, _, x0, y0, x1, y1 in u["geometrie"]["mots"]:
        boite = [int(2 * x0) - 2, int(2 * y0) - 2, int(2 * x1) + 3, int(2 * y1) + 3]
        assert im.crop(boite).getbbox()
        im.paste(0, tuple(boite))
    assert im.getbbox() is None and u["geometrie"]["rotation"] == rot


def test_pdf_protege_et_pdf_abime(client):
    r = client.importer("clos.pdf", fab.pdf(["secret"], mdp="abc"))
    assert r["etat"] == "illisible" and "mot de passe" in " ".join(r["avertissements"])
    quarantaine(client, "faux.pdf", b"%PDF-1.7\n" + b"\x01\x02 rien " * 50, "endommagé")


def test_image_exif_reste_une_declaration(client):
    r = client.importer("photo.jpg", fab.image("x", format_="JPEG", exif={0x0110: "Appareil A", 0x0132: "2020:01:02 03:04:05", 0x0112: 6}))
    assert r["etat"] == "partiel"
    s = client.get("/sources/S001")
    assert s["meta"]["exif_declare"]["Model"] == "Appareil A" and s["date_document"] is None
    assert "ne datent ni ne situent rien" in avertissements(client)
    u = unites(client)[0]
    assert (u["repere"], u["type"], u["geometrie"]["orientation_exif"], u["geometrie"]["ocr"]) == ("img1", "image", 6, "en_attente")


def test_bombe_de_pixels(client):
    def bloc(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    png = b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", 60000, 60000, 8, 2, 0, 0, 0)) + bloc(b"IDAT", zlib.compress(b"\0" * 1000)) + bloc(b"IEND", b"")
    quarantaine(client, "grande.png", png, "pixels")
    quarantaine(client, "coupee.png", fab.image("abc")[:3000], "tronquée")


def test_docx_paragraphes_tableaux_commentaires(client):
    from docx.oxml import parse_xml
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'

    def suivi(d):
        p = d.add_paragraph("Il était ")
        p._p.append(parse_xml(f'<w:del {ns} w:id="1" w:author="X"><w:r><w:delText>sept</w:delText></w:r></w:del>'))
        p._p.append(parse_xml(f'<w:ins {ns} w:id="2" w:author="X"><w:r><w:t>huit</w:t></w:r></w:ins>'))
        d.add_paragraph().add_run("caché").font.hidden = True
    assert client.importer("note.docx", fab.docx(suivi))["etat"] == "pret"
    u = {x["repere"]: x for x in unites(client)}
    assert u["par3"]["texte"] == "La porte était fermée." and "par2" not in u
    assert u["tab1!B2"]["texte"] == "porte close" and u["tab1!B2"]["type"] == "cellule"
    assert u["com1"]["type"] == "commentaire" and u["com1"]["geometrie"]["ancre"] == "par3" and u["com1"]["geometrie"]["auteur"] == "Relecteur"
    assert u["par4"]["texte"] == "Il était huit" and u["par4"]["geometrie"]["supprime"] == "sept"
    a = avertissements(client)
    assert "suppressions suivies : par4" in a and "texte masqué : par5" in a and "1 commentaire" in a
    assert client.post("/sources/S001/spans", {"ref": "S001@1:tab1!A2"})["texte"] == "7 h 10"


def test_docx_macro_signalee_jamais_lue(client):
    r = client.importer("m.docx", fab.remplacer(fab.docx(), word__vbaProject_dot_bin=b"Sub AutoOpen()"))
    assert r["etat"] == "pret" and "Macros" in " ".join(r["avertissements"]) and "annonce « .docx »" in " ".join(r["avertissements"])
    assert not any("AutoOpen" in x["texte"] for x in unites(client))


def test_xlsx_formules_inertes_et_feuille_masquee(client):
    assert client.importer("r.xlsx", fab.xlsx())["etat"] == "pret"
    u = {x["repere"]: x for x in unites(client)}
    assert u["Relevés!B8"]["texte"] == "=SUM(C3:C4)" and u["Relevés!B8"]["geometrie"]["formule"]
    assert u["Relevés!A2"]["texte"] == "007" and u["Relevés!C3"]["texte"] == "1.8" and u["com1"]["geometrie"]["cellule"] == "A1"
    assert "masquée(s) : Cachée" in avertissements(client) and u["Cachée!A1"]["texte"] == "valeur masquée"
    assert client.post("/sources/S001/spans", {"ref": "S001@1:Relevés!B8"})["texte"] == "=SUM(C3:C4)"


def test_archives_hostiles(client):
    d = fab.docx()
    quarantaine(client, "bombe.docx", fab.remplacer(d, word__document_dot_xml=b"<a>" + b" " * 40_000_000 + b"</a>"), "compression anormal")
    quarantaine(client, "xxe.docx", fab.remplacer(d, word__document_dot_xml=b'<!DOCTYPE a [<!ENTITY x SYSTEM "file:///etc/passwd">]><a>&x;</a>'), "XML hostile")
    f = io.BytesIO(d)
    import zipfile
    with zipfile.ZipFile(f, "a") as z:
        z.writestr("../../evasion.txt", "x")
    quarantaine(client, "evasion.docx", f.getvalue(), "sort de son dossier")
    quarantaine(client, "xxe.xlsx", fab.remplacer(fab.xlsx(), xl__sharedStrings_dot_xml=b'<!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>'), "XML hostile")


def test_nom_de_fichier_et_type_reel(client):
    r = client.importer("../../etc/photo.pdf", fab.image("x"))
    assert "octets sont de type image/png" in " ".join(r["avertissements"])
    assert client.get("/sources/S001")["remises"][0]["nom"] == "photo.pdf"
    r = client.importer("archive.zip", b"PK\x03\x04" + b"\0" * 60)
    assert r["etat"] == "non_reconnu"
    for infos in ({"droit": "libre"}, {"nature_version": "x"}, {"titre": 3}, {"transmissible": "oui"}):
        client.importer("a.txt", "a", statut=422, **infos)


def test_wav_segments_exacts_et_entete_menteur(client):
    assert client.importer("son.wav", fab.wav(150.5))["etat"] == "partiel"
    u = unites(client)
    assert [x["repere"] for x in u] == ["t0-60", "t60-120", "t120-150.5"]
    assert u[2]["geometrie"]["fin_s"] == "301/2" and u[0]["geometrie"]["timebase"] == "1/8000"
    client.importer("court.wav", fab.wav(100)[:400_000])
    assert "supérieure aux données présentes" in avertissements(client, "S002")
    # Une transcription saisie rend le segment cherchable sans toucher au son.
    assert client.get("/search", params={"q": "porte"})["total"] == 0
    for x in u:
        r = client.post("/sources/S001/corrections", {"repere": x["repere"], "texte": f"La porte grince {x['numero']}", "motif": "écoute du segment"})
    assert r["etat"] == "pret" and client.get("/search", params={"q": "porte"})["total"] == 3


def test_mp4_pistes_et_discontinuite(client):
    client.importer("v.mp4", fab.mp4(50))
    m = client.get("/sources/S001")["meta"]
    p = m["pistes"][0]
    assert (m["duree_s"], p["images_par_seconde"], p["paquets"], p["cadence_constante"], m["ruptures"]) == ("2", "25", 50, True, [])
    client.importer("t.mp4", fab.mp4(50, trou_apres=25))
    m = client.get("/sources/S002")["meta"]
    assert m["ruptures"] == [{"piste": 0, "de_s": "1", "a_s": "5"}] and "1 discontinuité" in avertissements(client, "S002")
    assert m["duree_s"] == "6" and not m["pistes"][0]["cadence_constante"]


def test_processus_isole():
    with pytest.raises(Douteux, match="mémoire"):
        isoler("epreuve", {"mode": "memoire"})
    with pytest.raises(Douteux):
        isoler("epreuve", {"mode": "temps"}, Bornes(cpu_s=1, delai_s=20))
    with pytest.raises(Douteux, match="interrompue après 1"):
        isoler("epreuve", {"mode": "temps"}, Bornes(delai_s=1))
    assert not [k for k in isoler("epreuve", {"mode": "env"})["env"] if k.startswith("CC_")]
    import errno
    assert isoler("epreuve", {"mode": "reseau"})["code"] in (errno.ENETUNREACH, errno.ENETDOWN)
