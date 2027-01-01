"""Dates civiles plus ou moins précises : « 2005 », « 2005-03 », « 2005-03-14 » ou « 2005-03-14T18:00 ». Jamais complétées."""
from __future__ import annotations

import calendar
import datetime as dt
from typing import Annotated

from pydantic import AfterValidator


def bornes(t: str) -> tuple[dt.datetime, dt.datetime]:
    """Premier et dernier instant compatibles avec la précision écrite."""
    try:
        if len(t) == 4:
            a, b = dt.date(int(t), 1, 1), dt.date(int(t), 12, 31)
        elif len(t) == 7:
            y, m = int(t[:4]), int(t[5:])
            a, b = dt.date(y, m, 1), dt.date(y, m, calendar.monthrange(y, m)[1])
        elif len(t) == 10:
            a = b = dt.date.fromisoformat(t)
        else:
            x = dt.datetime.fromisoformat(t).replace(tzinfo=None)
            return x, x
        return dt.datetime.combine(a, dt.time.min), dt.datetime.combine(b, dt.time(23, 59, 59))
    except ValueError:
        raise ValueError("Date attendue : 2005, 2005-03, 2005-03-14 ou 2005-03-14T18:00") from None


def _valide(t: str) -> str:
    bornes(t)
    return t


DateCivile = Annotated[str, AfterValidator(_valide)]


def avant(a: str, b: str) -> bool | None:
    """a certainement avant b ? None si les précisions se recouvrent."""
    (a1, a2), (b1, b2) = bornes(a), bornes(b)
    return True if a2 < b1 else False if a1 > b2 or (a1 == b1 and a2 == b2) else None


def connu_a(date: str | None, vue: str) -> bool | None:
    """Une information datée `date` était-elle disponible à la fin de la période `vue` ? None = on ne peut pas le dire."""
    if date is None:
        return None
    (d1, d2), (_, v2) = bornes(date), bornes(vue)
    return True if d2 <= v2 else False if d1 > v2 else None


def couvre(debut: str | None, fin: str | None, periode: tuple[str, str]) -> bool | None:
    """L'intervalle [debut, fin] contient-il toute la période ? Borne absente = inconnue."""
    p1, p2 = bornes(periode[0])[0], bornes(periode[1])[1]
    if debut and bornes(debut)[0] > p2 or fin and bornes(fin)[1] < p1:
        return False
    if debut is None or fin is None:
        return None
    return True if bornes(debut)[1] <= p1 and bornes(fin)[0] >= p2 or (bornes(debut)[0] <= p1 and bornes(fin)[1] >= p2) else None
