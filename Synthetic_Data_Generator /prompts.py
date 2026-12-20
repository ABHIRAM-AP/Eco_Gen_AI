"""
Prompt generator for synthetic events.
Template-based with slot filling, tagged by complexity, task_type, use_case.
~15% repeats/paraphrases for semantic cache training.
Optional hook to load user-supplied prompt pool from data/prompt_pool.csv.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from pathlib import Path
from typing import Optional
import hashlib

from .config import (
    COMPLEXITIES,
    TASK_TYPES,
    USE_CASES,
    GeneratorConfig,
    get_rng,
)


# ---------------------------------------------------------------------------
# Prompt Templates by Task Type & Complexity
# ---------------------------------------------------------------------------
PROMPT_TEMPLATES = {
    "chat": {
        "simple": [
            "Hello, how are you today?",
            "Hi there! What can you help me with?",
            "Good morning! Nice to meet you.",
            "Hey, what's up?",
            "Hi, I have a quick question.",
        ],
        "medium": [
            "Can you explain {topic} in simple terms?",
            "I'm curious about {topic}. Can you give me an overview?",
            "What are the key things to know about {topic}?",
            "Could you walk me through {topic} step by step?",
            "I'd like to understand {topic} better. Can you help?",
        ],
        "complex": [
            "Compare and contrast {topic1} and {topic2} in the context of {context}, highlighting the key trade-offs.",
            "Analyze the implications of {topic} for {domain}, considering both short-term and long-term effects.",
            "Given {constraint}, what would be the optimal approach to {topic} and why?",
            "Synthesize a comprehensive guide to {topic} covering {aspects}, with practical examples.",
            "Evaluate the strengths and weaknesses of {topic} when applied to {use_case}.",
        ],
    },
    "summarization": {
        "simple": [
            "Summarize this in one sentence: {text}",
            "Give me a brief summary of: {text}",
            "What's the main point of: {text}",
        ],
        "medium": [
            "Summarize the following text in 3-5 bullet points: {text}",
            "Provide a concise summary of {text} highlighting key findings.",
            "Create an executive summary of: {text}",
        ],
        "complex": [
            "Summarize {text} with focus on {aspect}, preserving technical details and nuance.",
            "Create a structured summary of {text} organized by {categories}, including quantitative metrics where available.",
            "Produce a comparative summary of {text1} and {text2}, noting agreements, disagreements, and gaps.",
        ],
    },
    "code": {
        "simple": [
            "Write a function to {task} in {language}.",
            "How do I {task} in {language}?",
            "Show me a code snippet for {task} in {language}.",
        ],
        "medium": [
            "Write a {language} function that {task} with proper error handling and type hints.",
            "Implement {algorithm} in {language} with comments explaining each step.",
            "Refactor this code to be more {quality}: {code}",
        ],
        "complex": [
            "Design a {pattern} pattern implementation in {language} for {use_case}, including tests and documentation.",
            "Optimize this {language} code for {metric} while maintaining {constraint}: {code}",
            "Build a complete {component} in {language} that handles {requirements}, with proper architecture.",
        ],
    },
    "extraction": {
        "simple": [
            "Extract the {entity} from: {text}",
            "What is the {entity} mentioned in: {text}",
            "Find the {entity} in this text: {text}",
        ],
        "medium": [
            "Extract all {entity_type} from the following text and return as a list: {text}",
            "Identify and categorize all {entity_type} in: {text}",
            "Pull out the key {entity_type} and their relationships from: {text}",
        ],
        "complex": [
            "Extract structured {schema} data from {text}, handling nested objects and optional fields.",
            "Parse {text} into a knowledge graph with entities {entity_types} and relations {relations}.",
            "Extract {entities} from {text} with confidence scores, resolving coreferences and ambiguities.",
        ],
    },
    "reasoning": {
        "simple": [
            "If {premise}, then what follows?",
            "Is {statement} true or false? Explain.",
            "What is the logical conclusion: {premise1}, {premise2}.",
        ],
        "medium": [
            "Solve this step by step: {problem}",
            "Given {premises}, what can you conclude about {question}?",
            "Analyze the argument: {argument}. Identify any fallacies.",
        ],
        "complex": [
            "Work through this multi-step reasoning problem: {problem}. Show all intermediate steps.",
            "Given {constraints}, find the optimal solution to {problem} and prove its correctness.",
            "Evaluate the logical consistency of {theory} with respect to {evidence}. Identify contradictions.",
        ],
    },
    "translation": {
        "simple": [
            "Translate to {target_lang}: {text}",
            "How do you say '{text}' in {target_lang}?",
            "Convert this to {target_lang}: {text}",
        ],
        "medium": [
            "Translate the following to {target_lang}, preserving tone and nuance: {text}",
            "Localize this content for {target_locale}: {text}",
            "Translate with context: {text} (context: {context})",
        ],
        "complex": [
            "Translate {text} to {target_lang} maintaining {style} style and domain-specific terminology for {domain}.",
            "Provide a transcreation of {text} for {target_culture}, adapting cultural references and idioms.",
            "Translate and align {source_text} with {target_text}, noting any semantic divergences.",
        ],
    },
}

# Slot fillers
SLOT_FILLERS = {
    "topic": [
        "machine learning", "climate change", "quantum computing", "renewable energy",
        "blockchain", "neural networks", "data privacy", "cloud computing",
        "robotics", "bioinformatics", "cryptocurrency", "augmented reality",
    ],
    "topic1": [
        "supervised learning", "solar power", "Python", "REST APIs", "SQL databases",
    ],
    "topic2": [
        "unsupervised learning", "wind power", "JavaScript", "GraphQL", "NoSQL databases",
    ],
    "context": [
        "production deployment", "research settings", "edge devices", "high-scale systems",
        "real-time applications", "resource-constrained environments",
    ],
    "domain": [
        "healthcare", "finance", "manufacturing", "education", "transportation",
        "agriculture", "entertainment", "cybersecurity",
    ],
    "constraint": [
        "limited memory", "low latency requirements", "strict privacy regulations",
        "budget constraints", "legacy system compatibility",
    ],
    "aspect": [
        "performance", "security", "scalability", "maintainability", "cost-efficiency",
    ],
    "use_case": [
        "fraud detection", "recommendation systems", "autonomous vehicles", "medical diagnosis",
        "language translation", "content moderation", "predictive maintenance",
    ],
    "aspects": [
        "architecture, training, and deployment", "theory, practice, and limitations",
        "design patterns, anti-patterns, and best practices",
    ],
    "text": [
        "The quick brown fox jumps over the lazy dog.",
        "Machine learning models require large amounts of training data.",
        "Climate change is one of the most pressing challenges of our time.",
        "The new policy takes effect next month.",
        "Researchers discovered a new species in the Amazon rainforest.",
    ],
    "text1": [
        "Study A shows significant improvement in accuracy.",
        "The first approach uses supervised learning.",
        "Method X reduces latency by 40%.",
    ],
    "text2": [
        "Study B reports no significant difference.",
        "The second approach uses self-supervised learning.",
        "Method Y improves throughput by 30%.",
    ],
    "categories": [
        "methodology, results, and conclusions",
        "background, approach, and findings",
        "problem, solution, and evaluation",
    ],
    "entity": [
        "person name", "organization", "date", "location", "monetary value",
    ],
    "entity_type": [
        "named entities", "technical terms", "product names", "metrics",
    ],
    "entities": [
        "proteins and genes", "financial instruments", "legal clauses",
    ],
    "schema": [
        "JSON", "XML", "Protobuf", "Avro",
    ],
    "entity_types": [
        "Person, Organization, Location", "Gene, Protein, Disease",
    ],
    "relations": [
        "interacts_with, located_in, part_of", "treats, causes, prevents",
    ],
    "premise": [
        "all humans are mortal", "it is raining", "the system is running",
    ],
    "premise1": [
        "if it rains, the ground gets wet", "all birds have feathers",
    ],
    "premise2": [
        "it is raining", "penguins are birds",
    ],
    "statement": [
        "the earth is flat", "2 + 2 = 5", "water boils at 100C at sea level",
    ],
    "problem": [
        "find the shortest path in a weighted graph",
        "prove that sqrt(2) is irrational",
        "design a cache with O(1) get and put",
    ],
    "premises": [
        "all A are B, all B are C", "the function is continuous and differentiable",
    ],
    "question": [
        "are all A also C?", "does the function have a maximum?",
    ],
    "argument": [
        "since it worked before, it will work again",
        "experts agree, so it must be true",
    ],
    "constraints": [
        "O(n log n) time, O(1) space", "must handle 1M requests/sec",
    ],
    "theory": [
        "the efficient market hypothesis", "the CAP theorem",
    ],
    "evidence": [
        "recent market anomalies", "new distributed database designs",
    ],
    "target_lang": [
        "Spanish", "French", "German", "Japanese", "Chinese", "Arabic",
    ],
    "target_locale": [
        "es-ES", "fr-FR", "de-DE", "ja-JP", "zh-CN",
    ],
    "context": [
        "formal business email", "casual conversation", "technical documentation",
    ],
    "style": [
        "formal", "casual", "technical", "marketing", "academic",
    ],
    "domain": [
        "legal", "medical", "technical", "financial", "literary",
    ],
    "target_culture": [
        "Latin American", "European", "East Asian", "Middle Eastern",
    ],
    "source_text": [
        "The user clicked the button.", "Please submit your application.",
    ],
    "target_text": [
        "El usuario hizo clic en el botón.", "Veuillez soumettre votre candidature.",
    ],
    "language": [
        "Python", "JavaScript", "TypeScript", "Go", "Rust", "Java",
    ],
    "algorithm": [
        "binary search", "quick sort", "Dijkstra's algorithm", "A* search",
    ],
    "quality": [
        "readable", "performant", "secure", "maintainable", "testable",
    ],
    "code": [
        "def foo(x): return x * 2", "for i in range(n): print(i)",
    ],
    "pattern": [
        "factory", "observer", "strategy", "builder", "singleton",
    ],
    "component": [
        "REST API server", "message queue consumer", "data pipeline",
    ],
    "requirements": [
        "authentication, rate limiting, and logging",
        "fault tolerance, horizontal scaling, and monitoring",
    ],
    "metric": [
        "latency", "memory usage", "CPU utilization", "throughput",
    ],
    "task": [
        "read a file", "parse JSON", "connect to a database", "send an HTTP request",
    ],
}


def _fill_template(template: str, rng: np.random.Generator) -> str:
    """Fill template slots with random choices from SLOT_FILLERS."""
    result = template
    # Find all {slot} patterns
    import re
    slots = re.findall(r'\{(\w+)\}', template)
    for slot in slots:
        if slot in SLOT_FILLERS:
            result = result.replace(f"{{{slot}}}", rng.choice(SLOT_FILLERS[slot]))
        else:
            # Unknown slot, leave as-is or use slot name
            result = result.replace(f"{{{slot}}}", f"[{slot}]")
    return result


def generate_prompts(
    events_df: pd.DataFrame,
    config: GeneratorConfig,
    rng: Optional[np.random.Generator] = None,
    prompt_pool_path: Optional[str] = None,
) -> pd.DataFrame:
    """
    Generate prompts for each event.

    Returns DataFrame with columns:
    - event_id (matches events.id)
    - prompt (the generated prompt text)
    - complexity (simple|medium|complex)
    - cluster_id (for semantic cache: same cluster = semantic duplicates)
    - is_duplicate_of (nullable event_id of the original if this is a repeat)
    """
    if rng is None:
        rng = get_rng(config.seed + 2000)

    n = len(events_df)

    # Load external prompt pool if provided
    external_prompts = []
    if prompt_pool_path and Path(prompt_pool_path).exists():
        try:
            pool_df = pd.read_csv(prompt_pool_path)
            if "prompt" in pool_df.columns:
                external_prompts = pool_df["prompt"].dropna().tolist()
        except Exception:
            pass

    # Determine complexity per event (skewed: more simple, fewer complex)
    complexity_probs = [0.5, 0.35, 0.15]
    complexities = rng.choice(COMPLEXITIES, size=n, p=complexity_probs)

    # Determine task_type per event
    task_types = rng.choice(TASK_TYPES, size=n)

    # Determine use_case per event
    use_cases = rng.choice(USE_CASES, size=n)

    # Cluster assignment for semantic cache (~15% repeats)
    # Create exactly n * repeat_rate duplicates, each pointing to a unique original
    n_duplicates = int(n * config.repeat_rate)
    n_originals = n - n_duplicates

    # Create cluster IDs: first n_originals get unique cluster IDs (1 to n_originals)
    # Duplicates get assigned to one of the original clusters
    cluster_ids = np.zeros(n, dtype=int)
    is_duplicate = np.zeros(n, dtype=bool)
    duplicate_of = np.full(n, -1, dtype=int)

    # Shuffle indices to randomize which events are originals vs duplicates
    shuffled_indices = rng.permutation(n)
    original_indices = shuffled_indices[:n_originals]
    duplicate_indices = shuffled_indices[n_originals:]

    # Assign cluster IDs to originals (1 to n_originals)
    for i, idx in enumerate(original_indices):
        cluster_ids[idx] = i + 1

    # Assign each duplicate to a random original's cluster
    for idx in duplicate_indices:
        orig_idx = rng.choice(original_indices)
        cluster_ids[idx] = cluster_ids[orig_idx]
        is_duplicate[idx] = True
        duplicate_of[idx] = events_df.iloc[orig_idx]["id"]

    # Generate prompts
    prompts = []
    for i in range(n):
        complexity = complexities[i]
        task_type = task_types[i]

        if is_duplicate[i] and external_prompts and rng.random() < 0.5:
            # Use external prompt pool for some duplicates (paraphrases)
            base_prompt = rng.choice(external_prompts)
            # Simple paraphrase: add prefix/suffix
            paraphrase_type = rng.choice(["prefix", "suffix", "reword"])
            if paraphrase_type == "prefix":
                prompt = f"Please {base_prompt.lower()}"
            elif paraphrase_type == "suffix":
                prompt = f"{base_prompt} Can you help?"
            else:
                prompt = f"In other words, {base_prompt.lower()}"
        else:
            # Generate from template
            templates = PROMPT_TEMPLATES.get(task_type, {}).get(complexity, [])
            if not templates:
                # Fallback
                templates = PROMPT_TEMPLATES["chat"][complexity]
            template = rng.choice(templates)
            prompt = _fill_template(template, rng)

        prompts.append(prompt)

    # Build output DataFrame
    prompt_df = pd.DataFrame({
        "event_id": events_df["id"].values,
        "prompt": prompts,
        "complexity": complexities,
        "cluster_id": cluster_ids,
        "is_duplicate_of": np.where(is_duplicate, duplicate_of, None),
    })

    return prompt_df


if __name__ == "__main__":
    from .config import get_config
    from .traffic import generate_timestamps, assign_model_and_gpu

    cfg = get_config(num_days=7, num_events=1000, seed=42)
    events = generate_timestamps(cfg)
    events = assign_model_and_gpu(events, cfg)
    prompts = generate_prompts(events, cfg)
    print(prompts.head(20))
    print(f"\nShape: {prompts.shape}")
    print(f"\nComplexity distribution:")
    print(prompts["complexity"].value_counts())
    print(f"\nDuplicate rate: {prompts['is_duplicate_of'].notna().mean():.2%}")
    print(f"\nSample prompts:")
    for _, row in prompts.head(10).iterrows():
        print(f"  [{row['complexity']}] {row['prompt'][:80]}...")