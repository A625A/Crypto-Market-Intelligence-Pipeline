import io
import zipfile

import pandas as pd
import pytest

from src.extractors import gdelt_news

DAY = pd.Timestamp("2026-03-10")


def article(themes, tone):
    return "\t".join(["20260310", "1", "", themes, "", "", "", f"{tone},1,2,3,4,5", "", "site", "link"])


def daily_file(*articles):
    header = "DATE\tNUMARTS\tCOUNTS\tTHEMES\tLOCATIONS\tPERSONS\tORGANIZATIONS\tTONE\tCAMEOEVENTIDS\tSOURCES\tSOURCEURLS"
    return io.BytesIO("\n".join([header, *articles, ""]).encode())


def test_a_day_becomes_one_row():
    row = gdelt_news.summarize(daily_file(
        article("TAX;ECON_BITCOIN", -2.0), article("ECON_BITCOIN;", 5.0),
        article("ECON_BITCOIN_OTHER", 90.0), article("", 90.0)), DAY)
    assert row == {"date": "2026-03-10", "articles": 4, "crypto_articles": 2, "crypto_tone": 1.5}


def test_a_day_without_crypto_news_has_no_tone():
    row = gdelt_news.summarize(daily_file(article("TAX", 1.0)), DAY)
    assert row["crypto_articles"] == 0
    assert row["crypto_tone"] is None


class Reply:
    def __init__(self, status, content=b""):
        self.status_code, self.content = status, content

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("download failed")


def zipped():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("day.csv", daily_file(article("ECON_BITCOIN", 1.0)).getvalue())
    return buffer.getvalue()


def test_only_missing_days_are_downloaded_and_gaps_are_skipped(tmp_path, monkeypatch):
    asked = []

    def get(url, timeout):
        asked.append(url[-20:-12])
        return Reply(404) if "20260311" in url else Reply(200, zipped())

    monkeypatch.setattr(gdelt_news.requests, "get", get)
    path = tmp_path / "news.csv"
    gdelt_news.collect("2026-03-12", "2026-03-12", path)
    asked.clear()
    result = gdelt_news.collect("2026-03-10", "2026-03-12", path)
    assert sorted(asked) == ["20260310", "20260311"]
    assert list(result["date"]) == ["2026-03-10", "2026-03-12"]
    assert list(pd.read_csv(path)["date"]) == ["2026-03-10", "2026-03-12"]


def test_a_failed_download_is_not_mistaken_for_a_gap(tmp_path, monkeypatch):
    monkeypatch.setattr(gdelt_news.requests, "get", lambda url, timeout: Reply(500))
    with pytest.raises(RuntimeError):
        gdelt_news.collect("2026-03-10", "2026-03-10", tmp_path / "news.csv")
