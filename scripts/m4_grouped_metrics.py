"""Exploratory, paired-dialogue accuracy analysis of frozen E1 or balanced runs.

Window groups use shared evidence coverage, never a policy's choice or correctness.
H is the harmonic mean of group accuracies, not F1 or the original net utility.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
from itertools import product

import numpy as np
import pandas as pd


KEYS = ["scenario", "seed", "t"]
ARMS = ("recent_short", "recent_long", "tfidf", "resolved_tfidf")
WINDOWS = ("short", "long_only", "beyond_long")
CUES = ("pronoun", "explicit")
CONFLICTS = ("none", "updated")
PARTITIONS = {
    "window3": ("window_group",),
    "window_cue6": ("window_group", "cue"),
    "window_cue_conflict12": ("window_group", "cue", "conflict"),
}
LEVELS = {"window_group": WINDOWS, "cue": CUES, "conflict": CONFLICTS}
METRICS = ("accuracy", "harmonic_accuracy", "worst_group_accuracy", "net_utility")


def digest(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def harmonic_accuracy(values, axis=-1):
    """Continuous zero-limit convention; no smoothing or arbitrary offset."""
    values = np.asarray(values, dtype=float)
    if values.shape[axis] == 0 or not np.isfinite(values).all():
        raise ValueError("H requires a nonempty finite group-accuracy vector.")
    if np.any((values < 0) | (values > 1)):
        raise ValueError("Group accuracies must be within [0, 1].")
    positive = np.all(values > 0, axis=axis)
    inverse = np.divide(1.0, values, out=np.zeros_like(values), where=values > 0)
    denominator = inverse.sum(axis=axis)
    return np.divide(values.shape[axis], denominator, out=np.zeros_like(denominator),
                     where=positive & (denominator > 0))


def group_labels(partition):
    return ["|".join(parts) for parts in product(*(LEVELS[col] for col in PARTITIONS[partition]))]


def add_group(frame, partition):
    result = frame.copy()
    result["group"] = result[list(PARTITIONS[partition])].astype(str).agg("|".join, axis=1)
    return result


def verify_sources(root, balanced):
    """Verify every consumed file against its run's existing checksum record."""
    root = Path(root).resolve()
    if balanced:
        receipt = root / "audit/verification.json"
        if not receipt.is_file():
            receipt = root / "verification.json"
        names = {"outcomes": "tables/outcomes.csv.gz", "replay": "tables/replay.csv.gz",
                 "dialogues": "data/dialogues.jsonl.gz"}
        for key, name in list(names.items()):
            if not (root / name).is_file() and (root / Path(name).name).is_file():
                names[key] = Path(name).name
    else:
        receipt = root / "manifest.json"
        names = {"outcomes": "tables/evaluation_outcomes.csv", "replay": "tables/replay.csv",
                 "dialogues": "data/evaluation_dialogues.jsonl.gz", "summary": "tables/method_summary.csv"}
    record = json.loads(receipt.read_text(encoding="utf-8"))
    expected = record.get("files")
    if not isinstance(expected, dict):
        raise ValueError(f"Missing files checksum mapping in {receipt}.")
    verified = {}
    for name in names.values():
        if name not in expected:
            raise ValueError(f"No frozen checksum for consumed input {name}.")
        actual = digest(root / name)
        if actual != expected[name]:
            raise ValueError(f"Source checksum mismatch: {name}.")
        verified[name] = actual
    return {key: root / name for key, name in names.items()}, {
        "receipt": str(receipt), "receipt_sha256": digest(receipt), "files": verified,
        "run_id": record.get("run_id"),
    }, record


def load_questions(path, balanced):
    records = []
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            episode = json.loads(line)
            for probe in episode["probes"]:
                explicit = bool(re.search(r"\bP\d+\b", probe["question"]))
                pronoun = bool(re.search(r"\bits\b", probe["question"], flags=re.I))
                if explicit == pronoun:
                    raise ValueError("Question must contain exactly one of explicit ID and pronoun cues.")
                cue = "explicit" if explicit else "pronoun"
                conflict = "updated" if probe.get("old_values") else "none"
                if balanced and (probe.get("cue") != cue or probe.get("conflict") != conflict):
                    raise ValueError("Balanced cue/conflict metadata disagrees with public text or old values.")
                records.append({
                    "scenario": episode["scenario"], "seed": episode["seed"], "t": probe["t"],
                    "question": probe["question"], "cue": cue, "conflict": conflict,
                    "qtype": probe.get("qtype", ""), "state": probe.get("state", ""),
                    "evidence_age": probe["end"] - probe["evidence"],
                    "planned_window": probe.get("window", ""), "block": probe.get("block", ""),
                })
    questions = pd.DataFrame(records)
    if questions.empty or questions.duplicated(KEYS).any():
        raise ValueError("Questions must have unique scenario/seed/t keys.")
    return questions


def validate_and_group(outcomes, replay, questions, balanced):
    for label, frame, unique in [("outcomes", outcomes, KEYS + ["arm"]),
                                 ("replay", replay, KEYS + ["method", "alg_seed"])]:
        required = set(unique + ["arm", "y", "cost", "utility", "coverage"])
        if not required.issubset(frame) or frame.duplicated(unique).any():
            raise ValueError(f"Missing columns or duplicate keys in {label}.")
        if not frame[["y", "coverage"]].isin([0, 1]).all().all():
            raise ValueError(f"Nonbinary outcomes in {label}.")
        if not np.isfinite(frame[["cost", "utility"]].to_numpy()).all() or frame.cost.lt(0).any():
            raise ValueError(f"Invalid cost or utility in {label}.")
    if set(outcomes.arm) != set(ARMS):
        raise ValueError("The common reference must contain exactly four frozen arms.")
    counts = outcomes.groupby(KEYS).arm.nunique()
    if not counts.eq(len(ARMS)).all() or len(counts) != len(questions):
        raise ValueError("Every question must have all four arm outcomes.")
    coverage = outcomes.pivot(index=KEYS, columns="arm", values="coverage")
    if (coverage.recent_short > coverage.recent_long).any():
        raise ValueError("Short-window evidence must also be covered by the nested long window.")
    reference = coverage.rename(columns={arm: arm + "_coverage" for arm in ARMS}).reset_index()
    reference["window_group"] = np.where(reference.recent_short_coverage.eq(1), "short",
                                         np.where(reference.recent_long_coverage.eq(1), "long_only", "beyond_long"))
    reference["retrieval_coverage"] = reference[["tfidf_coverage", "resolved_tfidf_coverage"]].max(axis=1)
    reference = reference.merge(outcomes.groupby(KEYS).y.max().rename("oracle_y").reset_index(),
                                on=KEYS, validate="one_to_one")
    questions = questions.merge(reference, on=KEYS, how="outer", validate="one_to_one", indicator=True)
    if not questions._merge.eq("both").all():
        raise ValueError("Dialogue and outcome question keys differ.")
    questions = questions.drop(columns="_merge")
    if balanced and not questions.planned_window.eq(questions.window_group).all():
        raise ValueError("Planned balanced window groups do not match observed evidence coverage.")

    wanted_methods = set(ARMS) | {"TS", "LaplaceCTS", "RuleRouter"}
    if balanced:
        wanted_methods = {"LaplaceCTS", "RuleRouter"}
    if set(replay.method) != wanted_methods:
        raise ValueError("Unexpected method set for this run type.")
    algorithm_seeds = sorted(replay.alg_seed.unique().tolist())
    if len(algorithm_seeds) != 2:
        raise ValueError("The frozen comparison requires two paired algorithm seeds.")
    reference_index = pd.MultiIndex.from_frame(questions[KEYS]).sort_values()
    for (_, _), block in replay.groupby(["method", "alg_seed"]):
        actual = pd.MultiIndex.from_frame(block[KEYS]).sort_values()
        if not actual.equals(reference_index):
            raise ValueError("Every method/algorithm seed must have the same complete question set.")
    joined = replay.merge(outcomes[KEYS + ["arm", "y", "cost", "utility", "coverage"]],
                          on=KEYS + ["arm"], suffixes=("", "_reference"), validate="many_to_one", how="left")
    for col in ("y", "cost", "utility", "coverage"):
        if not np.allclose(joined[col], joined[col + "_reference"], rtol=0, atol=1e-12):
            raise ValueError(f"Replay {col} does not agree with its selected arm outcome.")
    # The independently reconstructed question metadata is authoritative for groups.
    overlap = [col for col in questions.columns if col not in KEYS and col in replay.columns]
    joined = replay.drop(columns=overlap).merge(questions, on=KEYS, validate="many_to_one")
    return joined, questions.sort_values(KEYS).reset_index(drop=True), algorithm_seeds


def dialogue_arrays(frame, partition, methods):
    """Average within algorithm seed, then across seeds; require every group."""
    labels = group_labels(partition)
    frame = add_group(frame, partition)
    seeds = sorted(frame.seed.unique())
    algorithm_seeds = sorted(frame.alg_seed.unique())
    counts = frame.groupby(["seed", "method", "alg_seed", "group"]).size()
    full = pd.MultiIndex.from_product([seeds, methods, algorithm_seeds, labels], names=counts.index.names)
    if counts.reindex(full, fill_value=0).eq(0).any():
        raise ValueError(f"Missing group in one or more dialogues: {partition}.")
    grouped = frame.groupby(["seed", "method", "alg_seed", "group"])[["y", "cost", "utility"]].mean()
    grouped = grouped.groupby(["seed", "method", "group"]).mean()
    index = pd.MultiIndex.from_product([seeds, methods, labels], names=["seed", "method", "group"])
    cube = grouped.reindex(index).to_numpy().reshape(len(seeds), len(methods), len(labels), 3)
    overall = frame.groupby(["seed", "method", "alg_seed"])[["y", "cost", "utility"]].mean()
    overall = overall.groupby(["seed", "method"]).mean()
    full_overall = pd.MultiIndex.from_product([seeds, methods], names=["seed", "method"])
    overall = overall.reindex(full_overall).to_numpy().reshape(len(seeds), len(methods), 3)
    if not np.isfinite(cube).all() or not np.isfinite(overall).all():
        raise ValueError("Nonfinite dialogue-level metrics.")
    return seeds, labels, cube, overall


def bootstrap_scores(group_accuracy, overall_accuracy, indices, overall_utility=None):
    """Shared dialogue draws for methods/groups; reevaluate minima in every draw."""
    n_dialogues = len(group_accuracy)
    indices = np.asarray(indices)
    if indices.ndim != 2 or indices.shape[1] != n_dialogues or np.any((indices < 0) | (indices >= n_dialogues)):
        raise ValueError("Bootstrap indices must resample all independent dialogue units.")
    weights = np.zeros((len(indices), n_dialogues))
    np.add.at(weights, (np.arange(len(indices))[:, None], indices), 1 / n_dialogues)
    group_draws = np.einsum("bn,nmg->bmg", weights, group_accuracy)
    overall_draws = weights @ overall_accuracy
    # Rounding in weighted sums may exceed 1 by one ulp; clip only that numerical error.
    if np.any(group_draws < -1e-12) or np.any(group_draws > 1 + 1e-12):
        raise ValueError("Invalid bootstrapped probability.")
    group_draws = np.clip(group_draws, 0, 1)
    draw_metrics = [overall_draws, harmonic_accuracy(group_draws), group_draws.min(axis=-1)]
    means = group_accuracy.mean(axis=0)
    point_metrics = [overall_accuracy.mean(axis=0), harmonic_accuracy(means), means.min(axis=-1)]
    if overall_utility is not None:
        draw_metrics.append(weights @ overall_utility)
        point_metrics.append(overall_utility.mean(axis=0))
    draws = np.stack(draw_metrics, axis=-1)
    point = np.stack(point_metrics, axis=-1)
    return point, draws, group_draws


def support_table(questions):
    records = []
    for scenario, scenario_questions in questions.groupby("scenario", sort=True):
        for partition in PARTITIONS:
            labeled = add_group(scenario_questions, partition)
            for group in group_labels(partition):
                eligible = labeled[labeled.group.eq(group)]
                records.append(dict(scope="scenario", scenario=scenario, seed="ALL", partition=partition,
                                    group=group, questions=len(eligible), dialogues_present=eligible.seed.nunique(),
                                    total_dialogues=labeled.seed.nunique()))
                for seed, dialogue in labeled.groupby("seed", sort=True):
                    count = int(dialogue.group.eq(group).sum())
                    records.append(dict(scope="dialogue", scenario=scenario, seed=seed, partition=partition,
                                        group=group, questions=count, dialogues_present=int(count > 0), total_dialogues=1))
    return pd.DataFrame(records)


def analyze(replay, questions, balanced, bootstrap_resamples, bootstrap_seed):
    if bootstrap_resamples < 100:
        raise ValueError("Use at least 100 bootstrap draws.")
    partitions = list(PARTITIONS) if balanced else ["window3"]
    primary = "window_cue6" if balanced else "window3"
    methods = sorted(replay.method.unique())
    rng = np.random.default_rng(bootstrap_seed)
    summaries, groups, contrasts = [], [], []
    for scenario, scenario_replay in replay.groupby("scenario", sort=True):
        n_dialogues = scenario_replay.seed.nunique()
        indices = rng.integers(0, n_dialogues, size=(bootstrap_resamples, n_dialogues))
        for partition in partitions:
            seeds, labels, cube, overall = dialogue_arrays(scenario_replay, partition, methods)
            point, draws, group_draws = bootstrap_scores(cube[..., 0], overall[..., 0], indices, overall[..., 2])
            bounds = np.quantile(draws, [.025, .975], axis=0)
            group_bounds = np.quantile(group_draws, [.025, .975], axis=0)
            question_block = add_group(questions[questions.scenario.eq(scenario)], partition)
            count = question_block.groupby("group").size()
            for method_index, method in enumerate(methods):
                mean_groups = cube[:, method_index].mean(axis=0)
                row = dict(scenario=scenario, partition=partition, primary=partition == primary, method=method,
                           dialogues=len(seeds), questions=len(question_block), group_count=len(labels),
                           mean_cost=overall[:, method_index, 1].mean(), net_utility=overall[:, method_index, 2].mean(),
                           weakest_groups=";".join(label for label, value in zip(labels, mean_groups[:, 0])
                                                   if np.isclose(value, point[method_index, 2], rtol=0, atol=1e-12)))
                for metric_index, metric in enumerate(METRICS):
                    row[metric] = point[method_index, metric_index]
                    row[metric + "_low_95"] = bounds[0, method_index, metric_index]
                    row[metric + "_high_95"] = bounds[1, method_index, metric_index]
                summaries.append(row)
                for group_index, label in enumerate(labels):
                    groups.append(dict(scenario=scenario, partition=partition, primary=partition == primary,
                                       method=method, group=label, questions=int(count[label]), dialogues=len(seeds),
                                       accuracy=mean_groups[group_index, 0], mean_cost=mean_groups[group_index, 1],
                                       net_utility=mean_groups[group_index, 2],
                                       accuracy_low_95=group_bounds[0, method_index, group_index],
                                       accuracy_high_95=group_bounds[1, method_index, group_index]))
            cts, rule = methods.index("LaplaceCTS"), methods.index("RuleRouter")
            differences = draws[:, cts] - draws[:, rule]
            low, high = np.quantile(differences, [.025, .975], axis=0)
            for metric_index, metric in enumerate(METRICS):
                contrasts.append(dict(scenario=scenario, partition=partition, primary=partition == primary,
                                      contrast="LaplaceCTS_minus_RuleRouter", metric=metric, dialogues=len(seeds),
                                      LaplaceCTS=point[cts, metric_index], RuleRouter=point[rule, metric_index],
                                      difference=point[cts, metric_index] - point[rule, metric_index],
                                      low_95=low[metric_index], high_95=high[metric_index],
                                      interpretation="exploratory; no multiplicity adjustment"))
    return pd.DataFrame(summaries), pd.DataFrame(groups), pd.DataFrame(contrasts), support_table(questions)


def verify_original_summary(summary, archived):
    checked = summary[summary.primary].merge(archived, on=["scenario", "method"], validate="one_to_one", how="outer")
    if len(checked) != len(archived):
        raise ValueError("Original method summary has a different method/scenario universe.")
    errors = {}
    for fresh, old in [("accuracy", "y"), ("mean_cost", "cost"), ("net_utility", "utility")]:
        a, b = checked[fresh].to_numpy(), checked[old].to_numpy()
        if not np.allclose(a, b, rtol=0, atol=1e-10):
            raise ValueError(f"Original frozen summary mismatch for {fresh}.")
        errors[fresh] = float(np.max(np.abs(a - b)))
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--source-run", type=Path)
    sources.add_argument("--balanced-run", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--bootstrap-resamples", type=int, default=10_000)
    parser.add_argument("--bootstrap-seed", type=int, default=20261210)
    args = parser.parse_args(argv)
    balanced = args.balanced_run is not None
    root = (args.balanced_run or args.source_run).resolve()
    output = args.output.resolve()
    if output == root or root in output.parents:
        raise ValueError("Analysis output must be outside the frozen input run.")
    expected_outputs = ["tables/summary.csv", "tables/groups.csv", "tables/contrasts.csv", "tables/support.csv",
                        "tables/question_groups.csv.gz", "audit/verification.json"]
    if any((output / name).exists() for name in expected_outputs):
        raise FileExistsError("Analysis outputs already exist; choose a new output directory.")
    paths, provenance, receipt = verify_sources(root, balanced)
    outcomes = pd.read_csv(paths["outcomes"], float_precision="round_trip")
    replay = pd.read_csv(paths["replay"], float_precision="round_trip")
    questions = load_questions(paths["dialogues"], balanced)
    replay, questions, algorithm_seeds = validate_and_group(outcomes, replay, questions, balanced)
    summary, groups, contrasts, support = analyze(replay, questions, balanced, args.bootstrap_resamples, args.bootstrap_seed)
    archived_check = None
    if not balanced:
        archived_check = verify_original_summary(summary, pd.read_csv(paths["summary"], float_precision="round_trip"))
        expected = receipt["counts"]
        if (len(outcomes), len(replay), questions[["scenario", "seed"]].drop_duplicates().shape[0]) != (
                expected["outcomes"], expected["replay"], expected["dialogues"]):
            raise ValueError("Original frozen counts disagree with the consumed records.")
    output.joinpath("tables").mkdir(parents=True, exist_ok=True)
    output.joinpath("audit").mkdir(parents=True, exist_ok=True)
    for name, table in [("summary", summary), ("groups", groups), ("contrasts", contrasts), ("support", support)]:
        table.to_csv(output / "tables" / (name + ".csv"), index=False, lineterminator="\n")
    questions.to_csv(output / "tables/question_groups.csv.gz", index=False, lineterminator="\n",
                     compression={"method": "gzip", "mtime": 0})
    verification = {
        "analysis": "m4-grouped-accuracy-v1", "run_type": "balanced" if balanced else "original_E1",
        "primary_partition": "window_cue6" if balanced else "window3", "sources": provenance,
        "source_code_sha256": digest(Path(__file__)), "questions": len(questions), "outcomes": len(outcomes),
        "replay_rows": len(replay), "algorithm_seeds": algorithm_seeds, "new_api_calls": 0,
        "dialogues_by_scenario": questions.groupby("scenario").seed.nunique().to_dict(),
        "bootstrap": {"unit": "paired full dialogue", "resamples": args.bootstrap_resamples,
                      "seed": args.bootstrap_seed, "quantiles": [.025, .975], "family_adjusted": False},
        "definitions": {"accuracy": "Question mean within algorithm seed; mean seeds; equal mean dialogues.",
                        "harmonic_accuracy": "Harmonic mean of dialogue-averaged group accuracies; any zero gives zero.",
                        "worst_group_accuracy": "Minimum dialogue-averaged group accuracy; reselect group in each bootstrap draw.",
                        "window_group": "Shared recent_short and recent_long evidence coverage, independent of chosen policy and y.",
                        "net_utility": "Archived cost-sensitive net utility, retained as a main measure; not the harmonic score."},
        "interpretation": "Exploratory supplementary analysis; no significance or confirmatory claim.",
        "zero_group_caution": "Empirical zero and a degenerate bootstrap interval do not establish population accuracy is zero.",
        "original_summary_max_abs_errors": archived_check,
        "files": {name: digest(output / name) for name in expected_outputs if name != "audit/verification.json"},
    }
    (output / "audit/verification.json").write_text(json.dumps(verification, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(summary[summary.primary][["scenario", "method", *METRICS]].to_string(index=False))
    print(f"Saved verified exploratory analysis to {output}")


if __name__ == "__main__":
    main()
