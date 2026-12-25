import subprocess
import sys

import pytest

from src import run_pipeline


def test_steps_run_in_dependency_order():
    modules = run_pipeline.STEPS
    position = {module: index for index, module in enumerate(modules)}

    assert len(position) == len(modules)
    extract = [position[m] for m in modules if m.startswith("src.extractors.")]
    clean = [position[m] for m in modules if m.startswith("src.transformers.")]
    features = [position[m] for m in modules if m.endswith("_features")]
    assert len(extract) == len(clean) == len(features) == 4
    assert max(extract) < min(clean)
    assert max(clean) < min(features)
    # Dating CoinGecko rows against the price grid needs clean Binance data first.
    assert (position["src.transformers.clean_binance_ohlcv"]
            < position["src.transformers.clean_coingecko_market_chart"])
    assert max(features) < position["src.features.modeling_dataset"]
    assert modules[-1] == "src.models.baseline"


def test_every_step_is_an_importable_module():
    for module in run_pipeline.STEPS:
        __import__(module)


def test_a_failed_step_stops_the_run_and_is_named(monkeypatch):
    calls = []

    def fake_run(command, cwd):
        calls.append(command)
        return subprocess.CompletedProcess(command, 1 if command[-1] == "second" else 0)

    monkeypatch.setattr(run_pipeline.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError, match="second"):
        run_pipeline.run_steps(["first", "second", "third"])
    assert calls == [[sys.executable, "-m", "first"], [sys.executable, "-m", "second"]]


def test_missing_keys_are_all_reported_before_any_step_runs(monkeypatch, tmp_path):
    for name in ("FRED_API_KEY", "COINGECKO_API_KEY", "COINGECKO_DEMO_API_KEY",
                 "COINGECKO_PRO_API_KEY", "COINGECKO_API_PLAN"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(run_pipeline.fred_macro, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(run_pipeline.coingecko, "ENV_PATH", tmp_path / ".env")
    monkeypatch.setattr(run_pipeline, "run_steps",
                        lambda steps: pytest.fail("steps ran without API keys"))

    with pytest.raises(RuntimeError) as error:
        run_pipeline.main()
    assert "FRED_API_KEY" in str(error.value)
    assert "COINGECKO_API_KEY" in str(error.value)


def test_all_steps_run_when_keys_are_present(monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "test")
    monkeypatch.setenv("COINGECKO_API_KEY", "test")
    monkeypatch.setenv("COINGECKO_API_PLAN", "demo")
    ran = []
    monkeypatch.setattr(run_pipeline, "run_steps", ran.extend)
    run_pipeline.main()
    assert ran == run_pipeline.STEPS
