import pytest
from orchestrator_cli.multiplexers import rex_api
from rex_test_support import FakeRex


@pytest.fixture
def rex(monkeypatch):
    fake = FakeRex()
    monkeypatch.setattr(rex_api.subprocess, "run", fake.run)
    return fake
