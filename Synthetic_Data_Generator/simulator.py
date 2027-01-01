"""
Physics-style simulator for synthetic inference events.
Computes runtime, power draw, cost, energy using Layer 2 formulas.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from typing import Optional

from .config import (
    MODELS,
    GPUS,
    MODEL_BY_NAME,
    GPU_BY_NAME,
    REGION_BY_NAME,
    GeneratorConfig,
    get_rng,
)
from .carbon import get_carbon_at_timestamp


# Layer 2 constants (from energy.py)
_WS_PER_KWH = 3_600_000.0
_HW_UTILIZATION_EFFICIENCY = 0.45


def get_gpu_peak_tflops(gpu_model: Optional[str]) -> float:
    """Get peak TFLOPS for a GPU model (from repo's gpu_tdp_map.py)."""
    # Simplified map matching the repo
    peak_tflops_map = {
        "h100": 1979.0,
        "h100 sxm5": 1979.0,
        "h100 pcie": 1513.0,
        "a100": 312.0,
        "a100-sxm4-80gb": 312.0,
        "a100-pcie-80gb": 312.0,
        "a10g": 125.0,
        "l4": 121.0,
        "l40s": 733.0,
        "v100": 125.0,
        "rtx 4090": 165.0,
        "rtx 4080": 97.0,
        "rtx 3090": 71.0,
        "rtx 3080": 59.0,
        "t4": 65.0,
        "unknown": 312.0,
        "none": 10.0,
    }
    if not gpu_model:
        return peak_tflops_map["unknown"]
    key = gpu_model.strip().lower()
    if key in peak_tflops_map:
        return peak_tflops_map[key]
    for known_key, tflops in peak_tflops_map.items():
        if known_key in key or key in known_key:
            return tflops
    return peak_tflops_map["unknown"]


def get_gpu_tdp(gpu_model: Optional[str]) -> float:
    """Get TDP in Watts for a GPU model (from repo's gpu_tdp_map.py)."""
    tdp_map = {
        "h100": 700.0,
        "h100 sxm5": 700.0,
        "h100 pcie": 350.0,
        "a100": 400.0,
        "a100-sxm4-80gb": 400.0,
        "a100-pcie-80gb": 300.0,
        "a10g": 150.0,
        "l4": 72.0,
        "l40s": 350.0,
        "v100": 300.0,
        "rtx 4090": 450.0,
        "rtx 4080": 320.0,
        "rtx 3090": 350.0,
        "rtx 3080": 320.0,
        "t4": 70.0,
        "unknown": 300.0,
        "none": 65.0,
    }
    if not gpu_model:
        return tdp_map["unknown"]
    key = gpu_model.strip().lower()
    if key in tdp_map:
        return tdp_map[key]
    for known_key, tdp in tdp_map.items():
        if known_key in key or key in known_key:
            return tdp
    return tdp_map["unknown"]


def simulate_event(
    event_row: pd.Series,
    prompts_df: pd.DataFrame,
    carbon_df: pd.DataFrame,
    config: GeneratorConfig,
    rng: np.random.Generator,
) -> dict:
    """
    Simulate a single event's runtime, power, cost, energy.
    Returns dict with all computed fields.
    """
    # Look up prompt info
    prompt_row = prompts_df[prompts_df["event_id"] == event_row["id"]]
    if len(prompt_row) == 0:
        complexity = "medium"
        tokens_in = 100
        tokens_out = 200
    else:
        prompt_row = prompt_row.iloc[0]
        complexity = prompt_row["complexity"]

        # Token counts from complexity (lognormal)
        if complexity == "simple":
            tokens_in = int(rng.lognormal(mean=4.0, sigma=0.5))  # ~55
            tokens_out = int(rng.lognormal(mean=4.5, sigma=0.5))  # ~90
        elif complexity == "medium":
            tokens_in = int(rng.lognormal(mean=5.5, sigma=0.6))  # ~245
            tokens_out = int(rng.lognormal(mean=5.8, sigma=0.6))  # ~330
        else:  # complex
            tokens_in = int(rng.lognormal(mean=6.5, sigma=0.7))  # ~665
            tokens_out = int(rng.lognormal(mean=6.8, sigma=0.7))  # ~900

    # Clamp to reasonable ranges
    tokens_in = max(1, min(tokens_in, 32000))
    tokens_out = max(1, min(tokens_out, 32000))

    model = MODEL_BY_NAME[event_row["model_name"]]
    gpu = GPU_BY_NAME[event_row["gpu_model"]]
    region_config = REGION_BY_NAME[event_row["region"]]

    # 1. Runtime simulation
    # runtime_sec = ttft + tokens_out / (tps * gpu_speed / batch_penalty) + lognormal noise
    ttft = config.ttft_base[complexity]

    # Base tokens per second on reference GPU (T4)
    base_tps = model.tokens_per_sec_ref

    # GPU speed multiplier
    gpu_speed = gpu.speed_multiplier

    # Batch penalty: larger batches have slight overhead per token
    batch_size = event_row["batch_size"]
    batch_penalty = 1.0 + 0.05 * (batch_size - 1)  # 5% overhead per extra batch item

    # Effective throughput
    effective_tps = base_tps * gpu_speed / batch_penalty

    # Generation time
    gen_time = tokens_out / effective_tps

    # Lognormal noise
    noise = rng.lognormal(mean=0.0, sigma=config.runtime_noise_sigma)

    # Outlier (cold start)
    if rng.random() < config.outlier_rate:
        noise *= config.outlier_multiplier

    runtime_sec = (ttft + gen_time) * noise

    # 2. Power draw
    # power_draw_watts = gpu watts * utilization * num_gpus
    num_gpus = event_row["num_gpus_used"]

    # Utilization range based on model size
    params = model.param_count_b
    if params <= 8:
        util_range = config.util_range["small"]
    elif params <= 30:
        util_range = config.util_range["medium"]
    else:
        util_range = config.util_range["large"]

    utilization = rng.uniform(*util_range)

    # Base power = GPU load watts * utilization * num_gpus
    gpu_load_watts = gpu.load_watts
    power_draw_watts = gpu_load_watts * utilization * num_gpus

    # 3. Cost
    if model.provider == "gemini":
        # API pricing
        cost_usd = (tokens_in / 1_000_000) * model.cost_per_million_in + \
                   (tokens_out / 1_000_000) * model.cost_per_million_out
    else:
        # Ollama: GPU-hour cost
        cost_usd = gpu.cost_per_hour * (runtime_sec / 3600.0) * num_gpus

    # 4. Carbon intensity (from carbon series)
    carbon_intensity = get_carbon_at_timestamp(carbon_df, event_row["timestamp"], event_row["region"])

    # 5. Energy (Layer 2 Tier 1 formula: E = (P_active - P_idle) * runtime * PUE * num_gpus / 3.6e6)
    # For synthetic data, we don't have idle power measurements, so estimate
    # Idle power ~ 10-20% of load watts per GPU
    idle_power_per_gpu = gpu_load_watts * 0.15
    idle_power_total = idle_power_per_gpu * num_gpus

    incremental_power = max(power_draw_watts - idle_power_total, 0.0)
    pue = event_row["pue"] if "pue" in event_row and pd.notna(event_row["pue"]) else region_config.pue

    energy_kwh = (incremental_power * runtime_sec * pue * num_gpus) / _WS_PER_KWH

    # 6. Task type (from prompt if available, else random)
    if len(prompt_row) > 0 and "task_type" in prompt_row:
        task_type = prompt_row.get("task_type", rng.choice(["chat", "summarization", "code", "extraction", "reasoning", "translation"]))
    else:
        task_type = rng.choice(["chat", "summarization", "code", "extraction", "reasoning", "translation"])

    # 7. Use case (syn_ prefix for synthetic)
    use_case = f"syn_{rng.choice(['customer_support', 'code_review', 'document_summary', 'legal_review', 'research_analysis', 'marketing_copy', 'translation', 'data_extraction', 'reasoning_task', 'chatbot'])}"

    # 8. Provider
    provider = model.provider

    # 9. Param counts
    param_count_b = model.param_count_b
    active_param_count_b = model.active_param_count_b

    # 10. Missing value injection (~0.5% for optional fields)
    missing_mask = rng.random() < config.missing_rate

    result = {
        "model_name": event_row["model_name"],
        "task_type": task_type,
        "tokens_in": tokens_in,
        "tokens_out": tokens_out,
        "runtime_sec": round(runtime_sec, 4),
        "power_draw_watts": round(power_draw_watts, 2) if not missing_mask else None,
        "carbon_intensity": round(carbon_intensity, 2),
        "region": event_row["region"],
        "provider": provider,
        "pue": round(pue, 2),
        "gpu_model": event_row["gpu_model"],
        "num_gpus_used": int(num_gpus),
        "batch_size": int(batch_size),
        "cost_usd": round(cost_usd, 6),
        "department": event_row["department"],
        "use_case": use_case,
        "param_count_b": param_count_b,
        "active_param_count_b": active_param_count_b,
    }

    return result


def simulate_all_events(
    events_df: pd.DataFrame,
    prompts_df: pd.DataFrame,
    carbon_df: pd.DataFrame,
    config: GeneratorConfig,
    rng: Optional[np.random.Generator] = None,
) -> pd.DataFrame:
    """Simulate all events and return complete events DataFrame."""
    if rng is None:
        rng = get_rng(config.seed + 3000)

    results = []
    for _, event_row in events_df.iterrows():
        # Create a new RNG stream for each event for reproducibility
        event_rng = np.random.default_rng(rng.integers(0, 2**32))
        result = simulate_event(event_row, prompts_df, carbon_df, config, event_rng)
        result["id"] = event_row["id"]
        result["timestamp"] = event_row["timestamp"]
        results.append(result)

    df = pd.DataFrame(results)

    # Ensure column order matches the schema
    column_order = [
        "id", "model_name", "task_type", "tokens_in", "tokens_out",
        "runtime_sec", "power_draw_watts", "carbon_intensity", "region",
        "timestamp", "provider", "pue", "gpu_model", "num_gpus_used",
        "batch_size", "cost_usd", "department", "use_case",
        "param_count_b", "active_param_count_b",
    ]
    df = df[column_order]

    return df


if __name__ == "__main__":
    from .config import get_config
    from .traffic import generate_timestamps, assign_model_and_gpu
    from .prompts import generate_prompts
    from .carbon import generate_carbon_series

    cfg = get_config(num_days=7, num_events=1000, seed=42)
    events = generate_timestamps(cfg)
    events = assign_model_and_gpu(events, cfg)
    carbon = generate_carbon_series(cfg)
    prompts = generate_prompts(events, cfg)
    simulated = simulate_all_events(events, prompts, carbon, cfg)
    print(simulated.head(10))
    print(f"\nShape: {simulated.shape}")
    print(f"\nDtypes:\n{simulated.dtypes}")
    print(f"\nRuntime stats:")
    print(simulated["runtime_sec"].describe())
    print(f"\nPower stats:")
    print(simulated["power_draw_watts"].describe())
    print(f"\nEnergy (kWh) stats:")
    # Compute energy for display
    simulated["energy_kwh"] = (simulated["power_draw_watts"] * simulated["runtime_sec"] * simulated["pue"] * simulated["num_gpus_used"]) / 3_600_000
    print(simulated["energy_kwh"].describe())
    print(f"\nCost stats:")
    print(simulated["cost_usd"].describe())