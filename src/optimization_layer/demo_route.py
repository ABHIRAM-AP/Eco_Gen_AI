"""
Demo: run 5 sample prompts through the router and print decisions.

Usage:
    python -m src.optimization_layer.demo_route
"""

from __future__ import annotations

from src.optimization_layer.router.route import route, RouteRequest


def demo_one(prompt: str, department: str, company_id: str, tokens_in: int | None = None,
             tokens_out: int | None = None, candidate_regions: list[str] | None = None):
    """Run a single prompt through the router and print the decision."""
    req = RouteRequest(
        prompt=prompt,
        department=department,
        company_id=company_id,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        candidate_regions=candidate_regions or ["UK", "India", "Germany", "US-West", "Norway"],
    )
    dec = route(req)
    print(f"\n--- Prompt: '{prompt[:50]}...' ---")
    print(f"Complexity: {dec.complexity}")
    print(f"Chosen: {dec.chosen.model_name} in {dec.chosen.region}")
    print(f"  gCO2e: {dec.chosen.carbon_gco2eq:.4f}, cost: ${dec.chosen.cost_usd:.5f}, runtime: {dec.chosen.runtime_sec:.2f}s")
    print(f"Explanation: {dec.explanation[:120]}...")
    if dec.savings_vs_default.get("note"):
        print(f"Savings vs default: {dec.savings_vs_default['note']}")
    print(f"Alternatives: {[(a.model_name, a.region, round(a.carbon_gco2eq, 4)) for a in dec.alternatives[:3]]}")


def main():
    prompts = [
        ("Explain quantum computing in one sentence.", "Engineering", "default"),
        ("Write a Python function to merge two sorted lists.", "research", "strict_example"),
        ("Summarize this long document about climate policy.", "Marketing", "default"),
        ("Analyze the full architecture of our distributed system and propose a detailed migration plan with trade-offs and a step-by-step rollout schedule for every component across all regions.", "Engineering", "default"),
        ("Help me debug this crash in my Python code.", "Support", "default"),
    ]
    for prompt, dept, coid in prompts:
        demo_one(prompt, dept, coid)


if __name__ == "__main__":
    main()
