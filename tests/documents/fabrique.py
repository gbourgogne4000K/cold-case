"""Pièces d'essai fabriquées en mémoire. Aucun fichier réel."""
from __future__ import annotations

import io
import math
import struct
import wave
import zipfile

POLICE = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def pdf(pages: list, *, rotation: dict[int, int] | None = None, mdp: str | None = None) -> bytes:
    """Chaque page : texte (str), image PNG (bytes) ou None pour une page blanche."""
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    f = io.BytesIO()
    kw = {}
    if mdp:
        from reportlab.lib.pdfencrypt import StandardEncryption
        kw["encrypt"] = StandardEncryption(mdp)
    c = canvas.Canvas(f, pagesize=(400, 300), **kw)
    for i, p in enumerate(pages, 1):
        if rotation and i in rotation:
            c.setPageRotation(rotation[i])
        else:
            c.setPageRotation(0)
        if isinstance(p, bytes):
            c.drawImage(ImageReader(io.BytesIO(p)), 0, 0, 400, 300)
        elif p:
            for n, ligne in enumerate(p.splitlines()):
                c.drawString(40, 250 - 20 * n, ligne)
        c.showPage()
    c.save()
    return f.getvalue()


def image(texte: str, taille=(1600, 1200), corps=60, format_="PNG", exif: dict | None = None) -> bytes:
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", taille, "white")
    ImageDraw.Draw(im).multiline_text((80, 120), texte, fill="black", font=ImageFont.truetype(POLICE, corps), spacing=30)
    f = io.BytesIO()
    kw = {}
    if exif:
        e = Image.Exif()
        for k, v in exif.items():
            e[k] = v
        kw["exif"] = e
    im.save(f, format_, **kw)
    return f.getvalue()


def docx(modifier=None) -> bytes:
    from docx import Document
    d = Document()
    d.add_paragraph("Le témoin décrit la porte.")
    d.add_paragraph("")
    p = d.add_paragraph("La porte était fermée.")
    t = d.add_table(rows=2, cols=2)
    for (i, j), v in {(0, 0): "Heure", (0, 1): "Constat", (1, 0): "7 h 10", (1, 1): "porte close"}.items():
        t.cell(i, j).text = v
    d.add_comment(p.runs, text="À vérifier sur l'original", author="Relecteur", initials="R")
    if modifier:
        modifier(d)
    f = io.BytesIO()
    d.save(f)
    return f.getvalue()


def xlsx() -> bytes:
    from openpyxl import Workbook
    from openpyxl.comments import Comment
    w = Workbook()
    a = w.active
    a.title = "Relevés"
    a["A1"], a["B8"], a["C3"] = "Heure", "=SUM(C3:C4)", 1.8
    a["A2"] = "007"
    a["A1"].comment = Comment("colonne recopiée", "X")
    w.create_sheet("Cachée").sheet_state = "hidden"
    w["Cachée"]["A1"] = "valeur masquée"
    f = io.BytesIO()
    w.save(f)
    return f.getvalue()


def remplacer(archive: bytes, **parts) -> bytes:
    """Réécrit une archive en remplaçant ou en ajoutant des entrées (clé : chemin, « __ » pour « / », « _dot_ » pour « . »)."""
    s, f = zipfile.ZipFile(io.BytesIO(archive)), io.BytesIO()
    neuves = {k.replace("__", "/").replace("_dot_", "."): v for k, v in parts.items()}
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
        for i in s.infolist():
            if i.filename not in neuves:
                z.writestr(i.filename, s.read(i))
        for k, v in neuves.items():
            z.writestr(k, v)
    return f.getvalue()


def wav(duree_s: float = 150.5, frequence: int = 8000) -> bytes:
    f = io.BytesIO()
    with wave.open(f, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(frequence)
        n = int(duree_s * frequence)
        cycle = b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * k / 40))) for k in range(40))
        w.writeframes((cycle * (n // 40 + 1))[:n * 2])
    return f.getvalue()


def mp4(images: int = 50, ips: int = 25, trou_apres: int | None = None, trou: int = 100) -> bytes:
    """Vidéo muette. Avec `trou_apres`, les images suivantes sont décalées de `trou` images : une rupture dans le temps du flux."""
    from fractions import Fraction

    import av
    from PIL import Image
    f = io.BytesIO()
    with av.open(f, "w", format="mp4") as c:
        s = c.add_stream("mpeg4", rate=ips)
        s.codec_context.width, s.codec_context.height, s.codec_context.pix_fmt = 64, 48, "yuv420p"
        for i in range(images):
            im = av.VideoFrame.from_image(Image.new("RGB", (64, 48), (i * 5 % 255, 0, 0)))
            im.pts, im.time_base = i + (trou if trou_apres is not None and i >= trou_apres else 0), Fraction(1, ips)
            for p in s.encode(im):
                c.mux(p)
        for p in s.encode():
            c.mux(p)
    return f.getvalue()
