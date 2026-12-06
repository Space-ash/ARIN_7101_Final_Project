"""Construct an outcome-independent, balanced window-by-cue recall task.

The generator uses only the frozen short/long context builders to check window
placement. It never calls the answer reader or examines correctness. Existing
RuleRouter/LaplaceCTS implementations and their public inputs remain unchanged.
"""

from collections import Counter
from itertools import combinations, product

import numpy as np


WINDOWS = ("short", "long_only", "beyond_long")
CUES = ("pronoun", "explicit")
CONFLICTS = ("none", "updated")
CELLS = tuple(product(WINDOWS, CUES, CONFLICTS))
GROUPS = tuple(f"{window}__{cue}" for window, cue in product(WINDOWS, CUES))


def _settings(plan, cfg):
    settings = {
        "turns": plan.get("turns", 300),
        "projects": plan.get("projects", 6),
        "blocks": plan.get("blocks", 5),
        "block_turns": plan.get("block_turns", 60),
        "update_probability": plan.get("update_probability", 0.5),
        "alias_probability": plan.get("alias_probability", 0.5),
        "scenario": plan.get("scenario", "balanced"),
    }
    for key in ("turns", "projects", "blocks", "block_turns"):
        if type(settings[key]) is not int or settings[key] < 1:
            raise ValueError(f"{key} must be a positive integer")
    if settings["projects"] != 6:
        raise ValueError("The balanced attribute-bank design requires six projects")
    if settings["turns"] != settings["blocks"] * settings["block_turns"]:
        raise ValueError("turns must equal blocks times block_turns")
    if settings["block_turns"] % len(CELLS):
        raise ValueError("Each block must contain equal counts of the twelve cells")
    if cfg["T"] != settings["turns"]:
        raise ValueError("The dialogue length differs from the evaluation config")
    if cfg["budgets"]["recent_short"] != 128 or cfg["budgets"]["recent_long"] != 512:
        raise ValueError("The task fixes the original E1 short/long body budgets")
    for key in ("update_probability", "alias_probability"):
        value = settings[key]
        if not isinstance(value, (int, float)) or not np.isfinite(value) or not 0 <= value <= 1:
            raise ValueError(f"{key} must be a probability")
    return settings


def _coverage(view, evidence, namespace, cfg):
    short = namespace["select_context"](view, "recent_short", cfg)
    long = namespace["select_context"](view, "recent_long", cfg)
    flags = tuple(int(evidence in {message["id"] for message in context})
                  for context in (short, long))
    if flags == (1, 0):
        raise ValueError("The shorter suffix unexpectedly contains evidence absent from the longer suffix")
    window = "short" if flags[0] else ("long_only" if flags[1] else "beyond_long")
    return window, flags


def generate_balanced(seed, plan, namespace, cfg):
    """Return one audited-schema episode with equal twelve-cell block quotas.

    A project's immutable pairs are one of the six two-attribute combinations.
    Assigning each combination once gives two immutable pairs per project and
    three per attribute. Mutable pairs are the complement. Fillers never touch
    the current target project, and immutable values are never changed.
    """
    settings = _settings(plan, cfg)
    if isinstance(seed, bool) or not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    seed = int(seed)
    rng = np.random.default_rng(seed)
    projects = tuple(f"P{i + 1}" for i in range(settings["projects"]))
    attributes = tuple(namespace["M1_ATTRIBUTES"])
    if len(attributes) != 4:
        raise ValueError("Expected four frozen project attributes")
    aliases = namespace["M1_ATTRIBUTE_ALIASES"]
    pairs = tuple(product(projects, attributes))
    assignments = tuple(combinations(attributes, 2))
    order = rng.permutation(len(assignments))
    immutable = {project: set(assignments[int(index)]) for project, index in zip(projects, order, strict=True)}
    roles = {pair: "none" if pair[1] in immutable[pair[0]] else "updated" for pair in pairs}
    banks = {role: tuple(pair for pair in pairs if roles[pair] == role) for role in CONFLICTS}
    history, probes, facts = [], [], {}
    serial = 0

    def append(text):
        message_id = len(history)
        history.append({"id": message_id, "text": text})
        return message_id

    def write_fact(pair, *, update):
        nonlocal serial
        previous = facts.get(pair)
        if previous is not None and roles[pair] == "none" and update:
            raise ValueError("An immutable fact cannot acquire another value")
        versions = [] if previous is None else list(previous["versions"])
        if previous is None or update:
            serial += 1
            versions.append(f"V{seed * 1_000_000 + serial}")
        project, attribute = pair
        label = aliases[attribute] if rng.random() < settings["alias_probability"] else attribute
        evidence = append(f"For project {project}: the {label} is {versions[-1]}. "
                          f"{namespace['M1_SYSTEM_CONTEXT']}")
        facts[pair] = {"versions": versions, "evidence": evidence}
        return evidence

    # Every query target has a public fact. Updated pairs have a genuine older
    # value before any query; immutable pairs retain their initial value forever.
    for pair in pairs:
        write_fact(pair, update=True)
        if roles[pair] == "updated":
            write_fact(pair, update=True)

    per_cell = settings["block_turns"] // len(CELLS)
    for block in range(1, settings["blocks"] + 1):
        schedule = [cell for cell in CELLS for _ in range(per_cell)]
        for schedule_index in rng.permutation(len(schedule)):
            window, cue, conflict = schedule[int(schedule_index)]
            bank = banks[conflict]
            target = bank[int(rng.integers(len(bank)))]
            project, attribute = target
            evidence = write_fact(target, update=(conflict == "updated"
                                  and rng.random() < settings["update_probability"]))
            distractors = tuple(pair for pair in pairs if pair[0] != project)

            def distract():
                pair = distractors[int(rng.integers(len(distractors)))]
                message_id = write_fact(pair, update=(roles[pair] == "updated"
                                        and rng.random() < settings["update_probability"]))
                return namespace["count_input_units"](history[message_id]["text"])

            if window == "long_only":
                # At least three intervening facts keep the target outside the
                # last three messages. All these short facts fit inside 512.
                for _ in range(int(rng.integers(3, 8))):
                    distract()
            elif window == "beyond_long":
                # Require the intervening public suffix itself to exceed the
                # frozen long body budget. Never condition placement on answers.
                suffix_units = 0
                while suffix_units <= cfg["budgets"]["recent_long"]:
                    suffix_units += distract()

            # Both cue forms reference the same current focus, so changing the
            # surface form does not also change project identity or qtype.
            append(f"Focus is project {project}. We are reviewing pending requirements.")
            append("The next meeting will review progress and remaining questions.")
            label = aliases[attribute] if rng.random() < settings["alias_probability"] else attribute
            reference = "its" if cue == "pronoun" else project
            question = f"What is {reference} current {label}?"
            observed_window, flags = _coverage({"question": question, "history": history}, evidence, namespace, cfg)
            if observed_window != window:
                raise ValueError(f"Structural window placement failed for seed {seed}, turn {len(probes)}")
            versions = facts[target]["versions"]
            probes.append({
                "t": len(probes), "question": question, "end": len(history),
                "gold": versions[-1], "old_values": list(versions[:-1]), "evidence": evidence,
                "qtype": "recent", "state": "A", "block": block, "window": window,
                "cue": cue, "conflict": conflict, "group": f"{window}__{cue}",
                "age": len(history) - evidence, "short_covered": flags[0], "long_covered": flags[1],
            })
    return {"seed": seed, "scenario": settings["scenario"], "history": history, "probes": probes,
            "bank_assignment": [{"project": project, "attribute": attribute, "conflict": roles[(project, attribute)]}
                                for project, attribute in pairs]}


def audit_balanced(episode, plan, namespace, cfg):
    """Independently check text truth, actual windows, fixed banks and quotas.

    The frozen audit accepts only stable/abrupt envelopes. A shallow projected
    copy uses its stable/A envelope solely for text truth reconstruction; the
    stored experiment retains its own scenario and explicit balanced blocks.
    """
    settings = _settings(plan, cfg)
    projected = dict(episode, scenario="stable", probes=[dict(probe, state="A") for probe in episode["probes"]])
    original = namespace["audit_truth"](projected)
    errors = list(original["errors"])
    checks, probes = original["questions"], episode["probes"]
    if episode.get("scenario") != settings["scenario"] or len(probes) != settings["turns"]:
        errors.append("unexpected scenario or dialogue length")
    if len(checks) != len(probes):
        errors.append("the frozen truth audit did not return every question")

    projects = tuple(f"P{i + 1}" for i in range(settings["projects"]))
    attributes = tuple(namespace["M1_ATTRIBUTES"])
    records = episode.get("bank_assignment", [])
    roles = {(row.get("project"), row.get("attribute")): row.get("conflict") for row in records}
    if (len(records) != len(projects) * len(attributes)
            or set(roles) != set(product(projects, attributes)) or set(roles.values()) != set(CONFLICTS)):
        errors.append("missing, duplicate or invalid fact-bank assignments")
    for project in projects:
        if sum(role == "none" for (owner, _), role in roles.items() if owner == project) != 2:
            errors.append(f"{project}: immutable/mutable attribute allocation is not 2/2")
    for attribute in attributes:
        if sum(role == "none" for (_, attr), role in roles.items() if attr == attribute) != 3:
            errors.append(f"{attribute}: immutable/mutable project allocation is not 3/3")

    # Check the bank contract against all public facts, independent of probes.
    values = {}
    for message in episode["history"]:
        parsed = namespace["_m1_parse_fact"](message["text"])
        if parsed is not None:
            key = (parsed["project"], parsed["attribute"])
            values.setdefault(key, set()).add(parsed["value"])
    for key, role in roles.items():
        count = len(values.get(key, set()))
        if (role == "none" and count != 1) or (role == "updated" and count < 2):
            errors.append(f"{key}: observed values violate the declared fact bank")

    quota = Counter()
    group_counts = Counter()
    for index, (probe, check) in enumerate(zip(probes, checks)):
        errors.extend(f"t={index}: {error}" for error in check["errors"])
        block = index // settings["block_turns"] + 1
        cell = (probe.get("window"), probe.get("cue"), probe.get("conflict"))
        quota[(block, *cell)] += 1
        group_counts[probe.get("group")] += 1
        if probe.get("t") != index or probe.get("block") != block or cell not in CELLS:
            errors.append(f"t={index}: invalid turn, block or experimental cell")
            continue
        if probe.get("state") != "A" or probe.get("qtype") != "recent":
            errors.append(f"t={index}: unexpected stored state or focus relationship")
        if probe.get("group") != f"{cell[0]}__{cell[1]}":
            errors.append(f"t={index}: primary group disagrees with window and cue")
        observed_cues = tuple(int(value) for value in namespace["question_features"](probe["question"])[1:])
        if observed_cues != ((0, 1) if cell[1] == "pronoun" else (1, 0)):
            errors.append(f"t={index}: question features disagree with the cue allocation")
        target = (check.get("target_project"), check.get("target_attribute"))
        if roles.get(target) != cell[2]:
            errors.append(f"t={index}: target does not belong to the allocated fact bank")
        if bool(check.get("derived_old_values")) != (cell[2] == "updated"):
            errors.append(f"t={index}: independently parsed prior versions disagree with the update group")
        if check.get("target_project") != check.get("latest_focus"):
            errors.append(f"t={index}: cue forms do not reference the same current focus")
        evidence = check.get("derived_evidence")
        if evidence is None:
            errors.append(f"t={index}: no independently reconstructed latest evidence")
            continue
        view = namespace["public_view"](episode, probe)
        if set(view) != {"question", "history"}:
            errors.append(f"t={index}: evaluator-only fields leaked into the public view")
        observed_window, flags = _coverage(view, evidence, namespace, cfg)
        if observed_window != cell[0] or flags != (probe.get("short_covered"), probe.get("long_covered")):
            errors.append(f"t={index}: actual frozen window coverage disagrees with its label")
        if probe.get("age") != probe["end"] - evidence:
            errors.append(f"t={index}: evidence age differs from the public history")

    per_cell = settings["block_turns"] // len(CELLS)
    for block in range(1, settings["blocks"] + 1):
        for cell in CELLS:
            if quota[(block, *cell)] != per_cell:
                errors.append(f"block={block}, cell={cell}: quota differs from {per_cell}")
    return {
        "seed": episode["seed"], "scenario": episode["scenario"], "question_count": len(probes),
        "passed": original["passed"] and not errors, "frozen_truth_passed": original["passed"],
        "errors": errors, "history_messages": len(episode["history"]),
        "truth_projection": "stable/A envelope only; the stored balanced scenario is unchanged",
        "group_counts": dict(group_counts),
        "block_cells": [{"block": block, "window": window, "cue": cue, "conflict": conflict, "count": count}
                        for (block, window, cue, conflict), count in sorted(quota.items())],
        "questions": checks,
    }
