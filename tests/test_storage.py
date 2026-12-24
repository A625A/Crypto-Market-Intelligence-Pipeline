import json

import pandas as pd
import pytest

from src.storage import save


def test_save_creates_the_folder_and_picks_the_format_from_the_ending(tmp_path):
    frame = pd.DataFrame({"symbol": ["BTCUSDT"], "close": [42000.0]})
    folder = tmp_path / "data/processed"

    save(frame, folder / "prices.csv")
    save(frame, folder / "prices.parquet")
    save({"BTCUSDT": 42000}, folder / "prices.json")

    pd.testing.assert_frame_equal(pd.read_csv(folder / "prices.csv"), frame)
    pd.testing.assert_frame_equal(pd.read_parquet(folder / "prices.parquet"), frame)
    assert json.loads((folder / "prices.json").read_text()) == {"BTCUSDT": 42000}


def test_a_failed_save_keeps_the_old_file_and_leaves_nothing_behind(tmp_path):
    path = tmp_path / "prices.json"
    save({"day": 1}, path)

    with pytest.raises(TypeError):
        save({"day": 2, "broken": object()}, path)

    assert json.loads(path.read_text()) == {"day": 1}
    assert list(tmp_path.iterdir()) == [path]


def test_save_refuses_an_unknown_format(tmp_path):
    with pytest.raises(ValueError, match="use .csv, .parquet or .json"):
        save({}, tmp_path / "prices.xlsx")

    assert list(tmp_path.iterdir()) == []
