import pytest

from akko_isik.core import protocol


@pytest.fixture(autouse=True)
def fast_writes(monkeypatch):
    """Testlerde ayar yazma aralığı kısa: davranışı hızlıca sınayabilmek için (sınır testi kendi değerini koyar)."""
    monkeypatch.setattr(protocol.Keyboard, "MIN_WRITE_GAP", 0.05)
