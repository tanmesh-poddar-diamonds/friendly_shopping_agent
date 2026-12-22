from pathlib import Path

import pytest
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env", override=False)


@pytest.fixture(autouse=True)
def _conversations_in_tmp(tmp_path, monkeypatch):
    """Tests never write into the real conversations/ folder."""
    monkeypatch.setenv("FD_CONVERSATIONS_DIR", str(tmp_path / "conversations"))
    monkeypatch.setenv("FD_LOG_CONVERSATIONS", "1")
