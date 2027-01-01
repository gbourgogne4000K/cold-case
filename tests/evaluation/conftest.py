import pytest

from backend.evaluation import version
from tests.agents.outils import file_vide  # noqa: F401


@pytest.fixture(autouse=True)
def interface_stable(monkeypatch):
    """Une construction de l'interface lancée pendant les tests changerait, à raison, la version du logiciel."""
    monkeypatch.setattr(version, "_interface", lambda: b"interface de test")
