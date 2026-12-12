"""Les proves de qüestionari no han de llegir ni escriure la cache de la demo."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def cache_questionaris_temporal(tmp_path, monkeypatch):
    from app.services import cache_questionaris

    monkeypatch.setattr(cache_questionaris, "RUTA_BD", tmp_path / "questionaris.sqlite")
