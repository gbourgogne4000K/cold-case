"""Nombres exacts et intervalles partagés par les moteurs.

Transport : un entier JSON, ou une chaîne « 91/2 ». `None` = borne inconnue. « libre » = durée sans plafond.
Un flottant est refusé : il aurait déjà perdu la valeur écrite dans la pièce.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from fractions import Fraction
from numbers import Rational
from typing import Annotated, Any

from pydantic import BeforeValidator, WithJsonSchema

LIBRE = "libre"
_NOMBRE = re.compile(r"^[+-]?\d+(?:[.,]\d+|/\d+)?$")


def exact(v: Any) -> Fraction:
    """Entier, rationnel, « 91/2 », « 1,80 » ou « 1.80 » vers Fraction."""
    if isinstance(v, bool) or isinstance(v, float):
        raise ValueError(f"Valeur exacte attendue (entier, « 1,5 » ou « 3/2 »), reçu {v!r}")
    if isinstance(v, Rational):
        return Fraction(v)
    if isinstance(v, str):
        t = v.strip().replace("\u202f", "").replace("\u00a0", "").replace(" ", "").replace("\u2212", "-")
        if _NOMBRE.match(t) and not re.search(r"/0+$", t):
            return Fraction(t.replace(",", "."))
    raise ValueError(f"Nombre illisible : {v!r}")


def exact_ou_rien(v: Any) -> Fraction | None:
    return None if v is None or v == "" else exact(v)


def rendre(v: Any) -> Any:
    """Fraction vers transport JSON, récursivement dans les listes et dictionnaires."""
    if isinstance(v, bool) or v is None or isinstance(v, (str, int)):
        return v
    if isinstance(v, Rational):
        return int(v) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"
    if isinstance(v, dict):
        return {k: rendre(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [rendre(x) for x in v]
    if isinstance(v, (set, frozenset)):
        return sorted(rendre(x) for x in v)
    raise TypeError(f"Valeur non sérialisable en exact : {v!r}")


def lisible(v: Any, unite: str = "") -> str:
    """Affichage français : « 7,5 », « 1/3 ». Aucune décision ne se prend sur ce texte."""
    if v is None:
        return "inconnu"
    if v == LIBRE:
        return "libre"
    f = exact(v)
    d, q = f.denominator, 0
    while d % 10 == 0 or d % 2 == 0 or d % 5 == 0:
        d = d // 10 if d % 10 == 0 else d // 2 if d % 2 == 0 else d // 5
        q += 1
    if d != 1:
        t = f"{f.numerator}/{f.denominator}"
    else:
        n = 0
        while (f * 10 ** n).denominator != 1:
            n += 1
        ent = abs(int(f * 10 ** n))
        t = str(ent) if n == 0 else f"{ent // 10 ** n},{ent % 10 ** n:0{n}d}"
        t = ("-" if f < 0 else "") + t
    return f"{t} {unite}".strip()


def racine_affichee(carre: Fraction, decimales: int = 2) -> Fraction:
    """Racine carrée arrondie au plus près, pour l'affichage d'une distance seulement."""
    p = 10 ** decimales
    n = Fraction(carre) * p * p
    r = math.isqrt(int(n))
    return Fraction(r + (1 if n - r * r > r else 0), p)


@dataclass(frozen=True)
class Intervalle:
    """Intervalle exact. `min` ou `max` à None : pas de borne connue de ce côté."""
    min: Fraction | None
    max: Fraction | None
    min_inclus: bool = True
    max_inclus: bool = True

    @classmethod
    def de(cls, mini, maxi, min_inclus: bool = True, max_inclus: bool = True) -> Intervalle:
        return cls(exact_ou_rien(mini), exact_ou_rien(maxi), min_inclus, max_inclus)

    @classmethod
    def lu(cls, d) -> Intervalle:
        """Inverse de `json()`. Un maximum « libre » n'impose aucun plafond."""
        return cls.de(d.get("min"), None if d.get("max") == LIBRE else d.get("max"), d.get("min_inclus", True), d.get("max_inclus", True))

    @property
    def vide(self) -> bool:
        if self.min is None or self.max is None:
            return False
        return self.min > self.max or (self.min == self.max and not (self.min_inclus and self.max_inclus))

    def plus(self, o: Intervalle) -> Intervalle:
        """Somme de deux grandeurs indépendantes."""
        return Intervalle(None if self.min is None or o.min is None else self.min + o.min,
                          None if self.max is None or o.max is None else self.max + o.max,
                          self.min_inclus and o.min_inclus, self.max_inclus and o.max_inclus)

    def oppose(self) -> Intervalle:
        return Intervalle(None if self.max is None else -self.max, None if self.min is None else -self.min, self.max_inclus, self.min_inclus)

    def moins(self, o: Intervalle) -> Intervalle:
        return self.plus(o.oppose())

    def inter(self, o: Intervalle) -> Intervalle:
        def borne(a, ai, b, bi, choisir):
            if a is None:
                return b, bi
            if b is None:
                return a, ai
            return (a, ai and bi) if a == b else (a, ai) if choisir(a, b) == a else (b, bi)
        mi, mii = borne(self.min, self.min_inclus, o.min, o.min_inclus, max)
        ma, mai = borne(self.max, self.max_inclus, o.max, o.max_inclus, min)
        return Intervalle(mi, ma, mii, mai)

    def contient(self, x: Fraction) -> bool:
        return ((self.min is None or x > self.min or (x == self.min and self.min_inclus))
                and (self.max is None or x < self.max or (x == self.max and self.max_inclus)))

    def choisir(self) -> Fraction:
        """Une valeur admise, la première borne incluse quand elle existe."""
        if self.vide:
            raise ValueError("Intervalle vide")
        if self.min is not None and self.min_inclus:
            return self.min
        if self.max is not None and self.max_inclus:
            return self.max
        if self.min is None:
            return Fraction(0) if self.max is None else self.max - 1
        return self.min + 1 if self.max is None else (self.min + self.max) / 2

    def json(self) -> dict:
        return {"min": rendre(self.min), "max": rendre(self.max), "min_inclus": self.min_inclus, "max_inclus": self.max_inclus}


def _valider_exact(v: Any) -> Any:
    return v if v is None else rendre(exact(v))


# Champs Pydantic : la valeur reste un entier ou une chaîne rationnelle canonique.
Exact = Annotated[int | str, BeforeValidator(_valider_exact), WithJsonSchema({"type": "string", "examples": ["45", "1,80", "91/2"]})]
