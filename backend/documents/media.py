"""Son et vidéo : pistes, durées dans la base de temps du flux, ruptures, et découpage en segments stables.

Les durées sont des rationnels exacts en secondes, écrits « 91/2 ». Aucune transcription automatique n'est faite :
chaque segment reste sans texte jusqu'à une transcription saisie et relue.
"""
from __future__ import annotations

from fractions import Fraction
from pathlib import Path

from .extraction import Extraction, UniteExtraite, lecteur
from .isolement import Douteux

PAS = 60                # secondes par segment
MAX_SEGMENTS = 2880     # deux jours
MAX_RUPTURES = 200


def _q(f: Fraction) -> str:
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


def _borne(f: Fraction) -> str:
    """Repère lisible, à la milliseconde. La borne exacte est dans la géométrie."""
    return f"{float(f):.3f}".rstrip("0").rstrip(".")


def segments(duree: Fraction, timebase: str, avert: list[str]) -> list[UniteExtraite]:
    res, n = [], 0
    while n * PAS < duree and n < MAX_SEGMENTS:
        a, b = Fraction(n * PAS), min(Fraction((n + 1) * PAS), duree)
        n += 1
        res.append(UniteExtraite("segment", n, f"t{_borne(a)}-{_borne(b)}", moteur="aucun",
                                 geometrie={"debut_s": _q(a), "fin_s": _q(b), "timebase": timebase, "transcription": "a_faire"}))
    if n * PAS < duree:
        avert.append(f"Découpage arrêté à {MAX_SEGMENTS} segments.")
    avert.append("Aucune transcription : les segments sont écoutables et citables par intervalle, mais absents de la recherche.")
    return res


@lecteur("audio/x-wav", "audio/wav")
def wav(chemin: Path) -> Extraction:
    import wave
    try:
        with wave.open(str(chemin), "rb") as w:
            canaux, largeur, frequence, trames = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
    except (wave.Error, EOFError):
        return _par_flux(chemin, None, "audio")  # WAV non PCM
    if not frequence or not canaux:
        raise Douteux("En-tête WAV incohérent.")
    avert = []
    presentes = (chemin.stat().st_size - 44) // (canaux * largeur)
    if trames > presentes + 1:
        avert.append(f"Durée annoncée par l'en-tête supérieure aux données présentes : {trames} échantillons annoncés, {max(presentes, 0)} présents.")
        trames = max(presentes, 0)
    duree = Fraction(trames, frequence)
    if not duree:
        raise Douteux("Fichier son sans échantillon.")
    piste = {"indice": 0, "type": "audio", "codec": f"pcm {largeur * 8} bits", "canaux": canaux, "frequence": frequence,
             "duree_s": _q(duree), "timebase": f"1/{frequence}"}
    us = segments(duree, f"1/{frequence}", avert)
    return Extraction("audio", us, "partiel", {"segment": len(us)}, {"duree_s": _q(duree), "pistes": [piste], "echantillons": trames}, avert)


@lecteur("video/mp4", "audio/mp4", "video/x-m4v", "video/quicktime")
def mp4(chemin: Path) -> Extraction:
    return _par_flux(chemin, "mov", "video")


def _par_flux(chemin: Path, format_: str | None, support: str) -> Extraction:
    import av
    try:
        c = av.open(str(chemin), format=format_, options={"protocol_whitelist": "file"})
    except (av.error.FFmpegError, OSError, ValueError):
        raise Douteux("Conteneur multimédia illisible ou endommagé.") from None
    with c:
        avert, pistes, suivi = [], [], {}
        for s in c.streams:
            p = {"indice": s.index, "type": s.type, "codec": s.codec_context.name if s.codec_context else None,
                 "timebase": _q(s.time_base) if s.time_base else None,
                 "duree_s": _q(s.duration * s.time_base) if s.duration and s.time_base else None}
            if s.type == "video":
                p |= {"largeur": s.codec_context.width, "hauteur": s.codec_context.height, "images_annoncees": s.frames or None,
                      "images_par_seconde": _q(s.average_rate) if s.average_rate else None}
            elif s.type == "audio":
                p |= {"frequence": s.codec_context.sample_rate, "canaux": s.codec_context.channels}
            pistes.append(p)
            suivi[s.index] = {"pts": [], "fin": None, "base": s.time_base}
        if not any(p["type"] in ("video", "audio") for p in pistes):
            raise Douteux("Aucune piste son ou image.")
        try:
            for paquet in c.demux():
                if paquet.pts is not None:
                    suivi[paquet.stream.index]["pts"].append((paquet.pts, paquet.duration or 0))
        except av.error.FFmpegError:
            avert.append("Lecture du flux interrompue avant la fin : fichier tronqué ou abîmé.")
        duree, ruptures = Fraction(0), []
        for p in pistes:
            x = suivi[p["indice"]]
            if not x["pts"] or not x["base"]:
                continue
            pts, base = sorted(x["pts"]), x["base"]
            p["paquets"], p["debut_s"] = len(pts), _q(pts[0][0] * base)
            duree = max(duree, (pts[-1][0] + pts[-1][1]) * base)
            if p["type"] == "video" and p.get("images_annoncees") and len(pts) < p["images_annoncees"]:
                avert.append(f"Piste {p['indice']} : {len(pts)} images lues sur {p['images_annoncees']} annoncées.")
            ecarts = {b[0] - a[0] for a, b in zip(pts, pts[1:])}
            if p["type"] == "video":
                p["cadence_constante"] = len(ecarts) <= 1
            # Le pas habituel sert de repère : un conteneur peut étirer la dernière image sur tout le vide qui la suit.
            pas = sorted(b[0] - a[0] for a, b in zip(pts, pts[1:]))[(len(pts) - 1) // 2] if len(pts) > 1 else 0
            for a, b in zip(pts, pts[1:]):
                if pas and b[0] - a[0] > 2 * pas and len(ruptures) < MAX_RUPTURES:
                    ruptures.append({"piste": p["indice"], "de_s": _q((a[0] + pas) * base), "a_s": _q(b[0] * base)})
        if not duree:
            raise Douteux("Durée nulle ou inconnue.")
        if ruptures:
            avert.append(f"{len(ruptures)} discontinuité(s) dans les repères de temps du flux.")
        declare = {k: str(v)[:200] for k, v in c.metadata.items()}
        if "creation_time" in declare:
            avert.append("Date de création déclarée par le fichier : à confronter à une horloge de référence.")
    if support == "video" and not any(p["type"] == "video" for p in pistes):
        support = "audio"
    us = segments(duree, pistes[0]["timebase"] or "1/1", avert)
    return Extraction(support, us, "partiel", {"segment": len(us)},
                      {"duree_s": _q(duree), "pistes": pistes, "ruptures": ruptures, "declare": declare}, avert)
