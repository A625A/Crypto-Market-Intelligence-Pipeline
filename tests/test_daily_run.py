import pytest

from src import daily_run


@pytest.fixture
def calls(monkeypatch):
    made = []
    monkeypatch.setattr(daily_run.market, "refresh", lambda root: made.append(("refresh", root)))
    for name in ("evaluate", "issue"):
        monkeypatch.setattr(daily_run.ledger, name,
                            lambda root, name=name: made.append((name, root)) or 3)
    return made


def test_prices_come_first_then_scores_then_the_new_forecast(tmp_path, calls):
    daily_run.run(tmp_path)
    assert calls == [("refresh", tmp_path), ("evaluate", tmp_path), ("issue", tmp_path)]


def test_nothing_is_scored_or_saved_when_the_download_fails(tmp_path, calls, monkeypatch):
    def fail(root):
        raise ValueError("no internet")

    monkeypatch.setattr(daily_run.market, "refresh", fail)
    with pytest.raises(ValueError, match="no internet"):
        daily_run.run(tmp_path)
    assert calls == []
