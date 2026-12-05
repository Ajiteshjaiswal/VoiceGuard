
import pytest


@pytest.fixture(autouse=True)
def isolated_database(
    tmp_path,
    monkeypatch
):

    test_db = tmp_path / "test_voiceguard.db"

    monkeypatch.setenv(
        "VOICEGUARD_DB_PATH",
        str(test_db)
    )
