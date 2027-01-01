"""Erreurs métier, traduites en réponses structurées par l'API."""


class ErreurMetier(Exception):
    statut = 400
    code = "erreur"

    def __init__(self, message: str, **details):
        super().__init__(message)
        self.message = message
        self.details = details


class Invalide(ErreurMetier):
    statut, code = 422, "invalide"


class Introuvable(ErreurMetier):
    statut, code = 404, "introuvable"


class Interdit(ErreurMetier):
    statut, code = 403, "interdit"


class NonAuthentifie(ErreurMetier):
    statut, code = 401, "non_authentifie"


class TropDeTentatives(ErreurMetier):
    statut, code = 429, "trop_de_tentatives"


class Conflit(ErreurMetier):
    """Écriture concurrente. `details` porte la comparaison à présenter."""
    statut, code = 409, "conflit"


class CitationInvalide(Invalide):
    code = "citation_invalide"


class EnAttente(ErreurMetier):
    """Une entrée ou une décision manque : l'opération est mise en attente avec son motif."""
    statut, code = 409, "en_attente"
