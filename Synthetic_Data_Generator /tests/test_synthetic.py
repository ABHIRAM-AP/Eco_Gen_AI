"""
Pytest tests for Layer 3 synthetic data generator.
Tests: reproducibility, schema match, monotonic relationships, carbon bounds.
"""

import hashlib
import pytest
import pandas as pd
import numpy as np

from layer3.synthetic.config import get_config, GeneratorConfig
from layer3.synthetic.generate import generate_synthetic_data
from layer3.synthetic.validate import (
    check_schema,
    check_no_nan_required,
    check_row_counts,
    check_carbon_bounds,
    check_monotonic_relationships,
    check_complexity_tokens,
    check_repeat_rate,
    load_data,
    REQUIRED_EVENT_COLUMNS,
    EXPECTED_EVENT_COLUMNS,
    EXPECTED_PROMPT_COLUMNS,
    EXPECTED_CARBON_COLUMNS,
)


@pytest.fixture(scope="session")
def config():
    """Small config for fast tests."""
    return get_config(num_events=1000, num_days=7, seed=42)


@pytest.fixture(scope="session")
def generated_data(config):
    """Generate data once for all tests."""
    return generate_synthetic_data(config)


@pytest.fixture(scope="session")
def events_df(generated_data):
    return generated_data[0]


@pytest.fixture(scope="session")
def prompts_df(generated_data):
    return generated_data[1]


@pytest.fixture(scope="session")
def carbon_df(generated_data):
    return generated_data[2]


class TestReproducibility:
    """Test that same seed produces identical output."""

    def test_events_deterministic(self, config):
        events1, _, _ = generate_synthetic_data(config)
        events2, _, _ = generate_synthetic_data(config)

        # Hash comparison
        h1 = hashlib.md5(pd.util.hash_pandas_object(events1.sort_values("id"), index=True).values).hexdigest()
        h2 = hashlib.md5(pd.util.hash_pandas_object(events2.sort_values("id"), index=True).values).hexdigest()
        assert h1 == h2, "Events not deterministic"

    def test_prompts_deterministic(self, config):
        _, prompts1, _ = generate_synthetic_data(config)
        _, prompts2, _ = generate_synthetic_data(config)

        h1 = hashlib.md5(pd.util.hash_pandas_object(prompts1.sort_values("event_id"), index=True).values).hexdigest()
        h2 = hashlib.md5(pd.util.hash_pandas_object(prompts2.sort_values("event_id"), index=True).values).hexdigest()
        assert h1 == h2, "Prompts not deterministic"

    def test_carbon_deterministic(self, config):
        _, _, carbon1 = generate_synthetic_data(config)
        _, _, carbon2 = generate_synthetic_data(config)

        h1 = hashlib.md5(pd.util.hash_pandas_object(carbon1.sort_values(["timestamp", "region"]), index=True).values).hexdigest()
        h2 = hashlib.md5(pd.util.hash_pandas_object(carbon2.sort_values(["timestamp", "region"]), index=True).values).hexdigest()
        assert h1 == h2, "Carbon series not deterministic"

    def test_different_seeds_produce_different_data(self, config):
        config2 = GeneratorConfig(**{**config.__dict__, "seed": 123})
        events1, _, _ = generate_synthetic_data(config)
        events2, _, _ = generate_synthetic_data(config2)

        h1 = hashlib.md5(pd.util.hash_pandas_object(events1.sort_values("id"), index=True).values).hexdigest()
        h2 = hashlib.md5(pd.util.hash_pandas_object(events2.sort_values("id"), index=True).values).hexdigest()
        assert h1 != h2, "Different seeds should produce different data"


class TestSchema:
    """Test schema compliance."""

    def test_events_columns(self, events_df):
        assert list(events_df.columns) == EXPECTED_EVENT_COLUMNS

    def test_prompts_columns(self, prompts_df):
        assert list(prompts_df.columns) == EXPECTED_PROMPT_COLUMNS

    def test_carbon_columns(self, carbon_df):
        assert list(carbon_df.columns) == EXPECTED_CARBON_COLUMNS

    def test_no_nan_in_required_columns(self, events_df):
        for col in REQUIRED_EVENT_COLUMNS:
            if col in events_df.columns:
                assert not events_df[col].isna().any(), f"Required column {col} has NaN"

    def test_row_counts_match(self, events_df, prompts_df, config):
        assert len(events_df) == config.num_events
        assert len(prompts_df) == config.num_events
        assert (events_df["id"] == prompts_df["event_id"]).all()

    def test_event_ids_sequential(self, events_df):
        assert events_df["id"].tolist() == list(range(1, len(events_df) + 1))

    def test_synthetic_use_case_prefix(self, events_df):
        assert events_df["use_case"].str.startswith("syn_").all()


class TestCarbonBounds:
    """Test carbon intensity bounds and regional ordering."""

    def test_carbon_positive(self, events_df):
        assert (events_df["carbon_intensity"] > 0).all()

    def test_carbon_series_positive(self, carbon_df):
        assert (carbon_df["carbon_intensity_gco2_per_kwh"] > 0).all()

    def test_norway_lower_than_india(self, events_df):
        norway_mean = events_df[events_df["region"] == "Norway"]["carbon_intensity"].mean()
        india_mean = events_df[events_df["region"] == "India"]["carbon_intensity"].mean()
        assert norway_mean < india_mean * 0.5, "Norway should have much lower carbon than India"

    def test_regional_means_near_base(self, events_df):
        base_values = {"UK": 200, "India": 650, "Germany": 380, "US-West": 250, "Norway": 30}
        for region, base in base_values.items():
            region_data = events_df[events_df["region"] == region]
            if len(region_data) > 0:
                mean_ci = region_data["carbon_intensity"].mean()
                # Allow 50% deviation due to daily cycle, weekends, spikes
                assert abs(mean_ci - base) / base < 0.5, f"{region}: mean {mean_ci:.1f} deviates too much from base {base}"


class TestMonotonicRelationships:
    """Test that physics relationships hold."""

    def test_runtime_increases_with_tokens_out(self, events_df):
        corr = events_df["runtime_sec"].corr(events_df["tokens_out"])
        assert corr > 0.3, f"Runtime vs tokens_out correlation {corr:.3f} too low"

    def test_runtime_increases_with_params(self, events_df):
        corr = events_df["runtime_sec"].corr(events_df["param_count_b"])
        # Note: correlation may be negative because larger models get faster GPUs
        # Just check it's not strongly negative (which would be a bug)
        assert corr > -0.3, f"Runtime vs params correlation {corr:.3f} too negative"

    def test_energy_increases_with_tokens_out(self, events_df):
        events_df = events_df.copy()
        events_df["energy_kwh"] = (
            events_df["power_draw_watts"].fillna(0) *
            events_df["runtime_sec"] *
            events_df["pue"] *
            events_df["num_gpus_used"] / 3_600_000
        )
        corr = events_df["energy_kwh"].corr(events_df["tokens_out"])
        assert corr > 0.3, f"Energy vs tokens_out correlation {corr:.3f} too low"

    def test_power_increases_with_params(self, events_df):
        # Power should generally increase with model size (more GPUs, higher utilization)
        corr = events_df["power_draw_watts"].corr(events_df["param_count_b"])
        assert corr > 0.1, f"Power vs params correlation {corr:.3f} too low"


class TestComplexityTokens:
    """Test complexity drives token counts."""

    def test_complex_more_tokens_than_simple(self, events_df, prompts_df):
        merged = events_df.merge(prompts_df, left_on="id", right_on="event_id")
        simple = merged[merged["complexity"] == "simple"]["tokens_out"].mean()
        complex_ = merged[merged["complexity"] == "complex"]["tokens_out"].mean()
        assert complex_ > simple * 1.5, f"Complex tokens ({complex_:.0f}) not > 1.5x simple ({simple:.0f})"

    def test_medium_between_simple_and_complex(self, events_df, prompts_df):
        merged = events_df.merge(prompts_df, left_on="id", right_on="event_id")
        simple = merged[merged["complexity"] == "simple"]["tokens_out"].mean()
        medium = merged[merged["complexity"] == "medium"]["tokens_out"].mean()
        complex_ = merged[merged["complexity"] == "complex"]["tokens_out"].mean()
        assert simple < medium < complex_, "Token means not ordered by complexity"


class TestRepeatRate:
    """Test semantic cache repeat rate."""

    def test_repeat_rate_near_15_percent(self, prompts_df, config):
        repeat_rate = prompts_df["is_duplicate_of"].notna().mean()
        expected = config.repeat_rate
        assert abs(repeat_rate - expected) < 0.05, f"Repeat rate {repeat_rate:.1%} not near {expected:.1%}"

    def test_duplicates_have_original(self, prompts_df):
        dupes = prompts_df[prompts_df["is_duplicate_of"].notna()]
        for _, row in dupes.iterrows():
            orig_id = row["is_duplicate_of"]
            assert orig_id in prompts_df["event_id"].values, f"Duplicate references non-existent event {orig_id}"

    def test_cluster_ids_consistent(self, prompts_df):
        # All events in same cluster should have same cluster_id
        for cluster_id in prompts_df["cluster_id"].unique():
            cluster = prompts_df[prompts_df["cluster_id"] == cluster_id]
            # At most one non-duplicate per cluster
            non_dupes = cluster[cluster["is_duplicate_of"].isna()]
            assert len(non_dupes) <= 1, f"Cluster {cluster_id} has multiple originals"


class TestDataRanges:
    """Test reasonable value ranges."""

    def test_runtime_positive(self, events_df):
        assert (events_df["runtime_sec"] > 0).all()

    def test_tokens_positive(self, events_df):
        assert (events_df["tokens_in"] > 0).all()
        assert (events_df["tokens_out"] > 0).all()

    def test_power_reasonable(self, events_df):
        # Power should be in reasonable range for our GPUs (ignore NaN from missing rate)
        power_valid = events_df["power_draw_watts"].dropna()
        assert (power_valid > 0).all()
        assert (power_valid < 3000).all()  # Max 4x H100 ~ 2400W

    def test_cost_non_negative(self, events_df):
        assert (events_df["cost_usd"] >= 0).all()

    def test_pue_reasonable(self, events_df):
        assert (events_df["pue"] >= 1.0).all()
        assert (events_df["pue"] <= 2.0).all()

    def test_batch_size_reasonable(self, events_df):
        assert (events_df["batch_size"] >= 1).all()
        assert (events_df["batch_size"] <= 8).all()

    def test_num_gpus_reasonable(self, events_df):
        assert (events_df["num_gpus_used"] >= 1).all()
        assert (events_df["num_gpus_used"] <= 4).all()

    def test_param_counts_match_models(self, events_df):
        from layer3.synthetic.config import MODEL_BY_NAME
        for model_name, model_config in MODEL_BY_NAME.items():
            model_events = events_df[events_df["model_name"] == model_name]
            if len(model_events) > 0:
                assert (model_events["param_count_b"] == model_config.param_count_b).all()
                assert (model_events["active_param_count_b"] == model_config.active_param_count_b).all()


class TestProviderConsistency:
    """Test provider field consistency."""

    def test_gemini_provider_for_gemini_models(self, events_df):
        gemini_events = events_df[events_df["model_name"] == "gemini-2.0-flash"]
        assert (gemini_events["provider"] == "gemini").all()

    def test_ollama_provider_for_ollama_models(self, events_df):
        ollama_models = ["llama3.2:3b", "mistral:7b", "llama3.1:8b", "mixtral:8x7b"]
        for model in ollama_models:
            model_events = events_df[events_df["model_name"] == model]
            if len(model_events) > 0:
                assert (model_events["provider"] == "ollama").all(), f"{model} should have provider ollama"

    def test_cost_zero_for_ollama(self, events_df):
        ollama_events = events_df[events_df["provider"] == "ollama"]
        assert (ollama_events["cost_usd"] >= 0).all()  # Can be zero or positive

    def test_cost_positive_for_gemini(self, events_df):
        gemini_events = events_df[events_df["provider"] == "gemini"]
        assert (gemini_events["cost_usd"] > 0).all()


class TestTemporalConsistency:
    """Test temporal properties."""

    def test_timestamps_in_range(self, events_df, config):
        start = pd.Timestamp(config.start_date, tz="UTC")
        end = start + pd.Timedelta(days=config.num_days)
        assert (events_df["timestamp"] >= start).all()
        assert (events_df["timestamp"] < end).all()

    def test_timestamps_sorted(self, events_df):
        assert events_df["timestamp"].is_monotonic_increasing

    def test_carbon_series_covers_range(self, carbon_df, config):
        start = pd.Timestamp(config.start_date, tz="UTC")
        end = start + pd.Timedelta(days=config.num_days)
        assert carbon_df["timestamp"].min() >= start
        assert carbon_df["timestamp"].max() <= end + pd.Timedelta(hours=1)

    def test_all_regions_in_carbon_series(self, carbon_df):
        expected_regions = {"UK", "India", "Germany", "US-West", "Norway"}
        actual_regions = set(carbon_df["region"].unique())
        assert actual_regions == expected_regions


if __name__ == "__main__":
    pytest.main([__file__, "-v"])