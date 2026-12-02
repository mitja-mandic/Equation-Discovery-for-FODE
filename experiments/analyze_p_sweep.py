"""Rescore the 2026-11-27 full-refit campaigns for several LP exponents."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np

from Circuit_generation.circuit_export import load_circuits
from fitting_parameters.train_refactored import evaluate_impedance


PROJECT_DIR = Path(__file__).resolve().parents[1]
CAMPAIGNS = PROJECT_DIR / "Results" / "campaigns"
PLAN = PROJECT_DIR / "experiments" / "weekend_20261127" / "plan.csv"
OUTPUT = PROJECT_DIR / "Results" / "analysis" / "p_sweep_full_refit_20261127"
GRAMMARS = ("no_G_relaxed", "no_G_no_W_relaxed")
EXPONENTS = (0.25, 0.5, 1.0, 2.0)
METRICS = ("lp_bic", "scaled_lp_bic")
ALPHA_HALF_TOLERANCE = 0.05
FIELDS = (
    "dataset_id", "format", "grammar", "maximum_elements", "metric", "p",
    "status", "selected_circuit", "score", "element_count", "parameter_count",
    "success", "structure_match", "true_circuit", "cpe_alphas",
    "cpe_alpha_near_half", "clean_nrmse", "summary_path",
)


def _split_top_level(expression: str, separator: str) -> list[str]:
    """Split a circuit expression without crossing parenthesized networks."""
    parts = []
    depth = 0
    start = 0
    index = 0
    while index < len(expression):
        character = expression[index]
        if character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
        elif depth == 0 and expression.startswith(separator, index):
            parts.append(expression[start:index])
            index += len(separator)
            start = index
            continue
        index += 1
    parts.append(expression[start:])
    return parts


def _structure(
    expression: str, *, replace_w: bool = False,
    replace_half_cpe: bool = False, parameters: dict | None = None,
) -> tuple:
    """Canonical series/parallel topology, independent of parameter labels."""
    expression = expression.strip()
    while expression.startswith("(") and expression.endswith(")"):
        depth = 0
        for index, character in enumerate(expression):
            depth += (character == "(") - (character == ")")
            if depth == 0:
                break
        if index != len(expression) - 1:
            break
        expression = expression[1:-1].strip()
    for separator, kind in ((" + ", "series"), (" || ", "parallel")):
        parts = _split_top_level(expression, separator)
        if len(parts) > 1:
            children = [
                _structure(
                    part, replace_w=replace_w,
                    replace_half_cpe=replace_half_cpe, parameters=parameters,
                )
                for part in parts
            ]
            flattened = []
            for child in children:
                flattened.extend(child[1] if child[0] == kind else (child,))
            return (kind, tuple(sorted(flattened, key=repr)))
    if expression == "Rs":
        kind = "Rs"
    elif expression.startswith("CPE("):
        kind = "CPE"
        if replace_half_cpe:
            match = re.fullmatch(r"CPE\([^,]+,\s*(alpha\w*)\)", expression)
            if match is None or parameters is None:
                raise ValueError(f"Cannot identify true CPE exponent: {expression!r}")
            if abs(float(parameters[match.group(1)]) - 0.5) <= 1e-12:
                kind = "W"
    elif expression.startswith("W("):
        kind = "CPE" if replace_w else "W"
    elif expression.startswith("L("):
        kind = "L"
    elif expression.startswith("G("):
        kind = "G"
    elif re.fullmatch(r"R\d*", expression):
        kind = "R"
    else:
        raise ValueError(f"Unrecognized circuit expression: {expression!r}")
    return (kind,)


def _complex_array(value: dict) -> np.ndarray:
    return np.asarray(value["real"]) + 1j * np.asarray(value["imag"])


@lru_cache(maxsize=4)
def _circuit_map(collection: Path) -> dict:
    return {str(circuit): circuit for circuit in load_circuits(collection)}


def _score(
    measured: np.ndarray, predicted: np.ndarray, real_divisor: np.ndarray,
    imag_divisor: np.ndarray, p: float, parameter_count: int,
) -> float:
    error = predicted - measured
    lp_error = np.mean(
        (np.abs(error.real) / real_divisor) ** p
        + (np.abs(error.imag) / imag_divisor) ** p
    )
    n = 2 * len(measured)
    return float(n * np.log(lp_error) + parameter_count * np.log(n))


def _alpha_fields(circuit: str, parameters: dict) -> tuple[str, bool]:
    labels = re.findall(r"CPE\([^,]+,\s*(alpha\w*)\)", circuit)
    values = [(label, float(parameters[label])) for label in labels]
    near_half = any(abs(value - 0.5) <= ALPHA_HALF_TOLERANCE for _, value in values)
    marked = "; ".join(
        f"{label}={value:.6g}{'*' if abs(value - 0.5) <= ALPHA_HALF_TOLERANCE else ''}"
        for label, value in values
    )
    return marked, near_half


def _dataset_rows(dataset: dict[str, str], grammar: str, maximum_elements: int) -> list[dict]:
    base = {
        "dataset_id": dataset["dataset_id"], "format": dataset["format"],
        "grammar": grammar, "maximum_elements": maximum_elements,
    }
    campaign = CAMPAIGNS / f"weekend_20261127_{grammar}_{maximum_elements}_full_refit"
    summaries = list((campaign / "runs" / dataset["dataset_id"] / "Results" / "fit_results").glob(
        "*fit_summary_refined.json"
    ))
    if len(summaries) != 1:
        return [
            {**base, "metric": metric, "p": p, "status": "missing_refined_summary"}
            for metric in METRICS for p in EXPONENTS
        ]
    path = summaries[0]
    document = json.loads(path.read_text(encoding="utf-8"))
    if not document.get("run_settings", {}).get("refine_all"):
        raise ValueError(f"Not a full refit: {path}")
    info = document["dataset_info"]
    frequency = np.asarray(info["frequency_hz"], dtype=float)
    measured = _complex_array(info["measured_impedance_ohm"])
    divisors = info["fitting_residual_divisors"]
    scales = {
        "lp_bic": (np.ones_like(frequency), np.ones_like(frequency)),
        "scaled_lp_bic": (np.asarray(divisors["real"]), np.asarray(divisors["imag"])),
    }
    collection_name = str(document["circuit_collection"]).replace("\\", "/").split("/")[-1]
    collection = PROJECT_DIR / "data" / "circuits" / collection_name
    circuits = _circuit_map(collection)
    truth = document.get("true_circuit")
    clean = None
    if dataset["format"] == "simulated":
        if not truth:
            raise ValueError(f"Missing true circuit: {path}")
        source_path = PROJECT_DIR / dataset["path"]
        with source_path.open("rb") as handle:
            source_hash = hashlib.file_digest(handle, "sha256").hexdigest()
        if source_hash != info["source_sha256"]:
            raise ValueError(f"Simulation source hash differs: {path}")
        with np.load(source_path, allow_pickle=False) as source:
            if not np.allclose(frequency, source["F"]):
                raise ValueError(f"Simulation frequencies differ: {path}")
            metadata = json.loads(str(source["metadata_json"].item()))
            if truth != metadata["circuit"] or document.get("true_parameters") != metadata["parameters"]:
                raise ValueError(f"Simulation truth differs: {path}")
            clean = np.asarray(source["Z_clean"])
    best: dict[tuple[str, float], tuple[float, dict, np.ndarray]] = {}
    for record in document["circuit_metrics"]:
        circuit = circuits[record["circuit"]]
        predicted = evaluate_impedance(circuit, frequency, record["parameters"])
        for metric, (real_divisor, imag_divisor) in scales.items():
            for p in EXPONENTS:
                score = _score(
                    measured, predicted, real_divisor, imag_divisor, p,
                    record["parameter_count"],
                )
                if p == 0.5 and record.get(metric) is not None and not np.isclose(
                    score, record[metric], atol=1e-6, rtol=1e-9,
                ):
                    raise ValueError(f"Saved {metric} differs from recalculation: {path}, {circuit}")
                key = (metric, p)
                if np.isfinite(score) and (key not in best or score < best[key][0]):
                    best[key] = (score, record, predicted)
    rows = []
    for metric in METRICS:
        for p in EXPONENTS:
            row = {**base, "metric": metric, "p": p, "summary_path": str(path.relative_to(PROJECT_DIR))}
            if (metric, p) not in best:
                rows.append({**row, "status": "no_finite_score"})
                continue
            score, selected, predicted = best[(metric, p)]
            circuit = selected["circuit"]
            alphas, near_half = _alpha_fields(circuit, selected["parameters"])
            structure_match = "not_applicable"
            if truth:
                if _structure(circuit) == _structure(truth):
                    structure_match = "exact"
                elif _structure(circuit) == _structure(truth, replace_w=True):
                    structure_match = "W_as_CPE"
                elif _structure(circuit) == _structure(
                    truth, replace_half_cpe=True,
                    parameters=document["true_parameters"],
                ):
                    structure_match = "CPE_as_W"
                else:
                    structure_match = "different"
            clean_nrmse = ""
            if clean is not None:
                clean_nrmse = float(np.sqrt(np.mean(np.abs(predicted - clean) ** 2) / np.mean(np.abs(clean) ** 2)))
            rows.append({
                **row, "status": "ok", "selected_circuit": circuit, "score": score,
                "element_count": selected["element_count"],
                "parameter_count": selected["parameter_count"],
                "success": selected["success"], "structure_match": structure_match,
                "true_circuit": truth or "", "cpe_alphas": alphas,
                "cpe_alpha_near_half": near_half, "clean_nrmse": clean_nrmse,
            })
    return rows


def _write_summary(rows_by_size: dict[int, list[dict]], missing: Counter) -> None:
    lines = [
        "# LP-BIC p sweep on full refits (2026-11-27)",
        "",
        "Each CSV row selects the lowest finite score among all refined circuits for one",
        "dataset, grammar, metric and p. The same fitted parameters are rescored; no",
        "optimizer runs were repeated. Scores at different p values have different",
        "scales and should not be compared numerically across columns.",
        "",
        "`exact` ignores parameter labels and series/parallel order; `W_as_CPE`",
        "matches after replacing each true W by a CPE at the same structural",
        "position. `CPE_as_W` matches after replacing a true CPE whose alpha is",
        "exactly 0.5 by W. A `*` after a fitted CPE alpha means |alpha - 0.5| <= 0.05;",
        "the CSV also retains every alpha's numerical value. This mark alone does",
        "not prove that a CPE occupies the true W position.",
        "",
        f"Missing or unusable selections: {sum(missing.values())} ({dict(missing)}).",
    ]
    for size, rows in rows_by_size.items():
        lines += [
            "", f"## {size} elements", "",
            f"[Detailed table](p_sweep_{size}_elements.csv): {len(rows)} selections",
            "across four simulated and eight real datasets per grammar.", "",
            "Simulated structure recovery, shown as exact / W-as-CPE / CPE-as-W / different",
            "out of four datasets:", "",
            "| Grammar | Metric | p=0.25 | p=0.5 | p=1 | p=2 |",
            "| --- | --- | ---: | ---: | ---: | ---: |",
        ]
        for grammar in GRAMMARS:
            for metric in METRICS:
                cells = []
                for p in EXPONENTS:
                    group = [
                        row for row in rows if row["grammar"] == grammar
                        and row["metric"] == metric and row["p"] == p
                        and row["format"] == "simulated"
                    ]
                    counts = Counter(row["structure_match"] for row in group)
                    cells.append(
                        f"{counts['exact']} / {counts['W_as_CPE']} / {counts['CPE_as_W']} / {counts['different']}"
                    )
                lines.append(f"| {grammar} | {metric} | " + " | ".join(cells) + " |")
        lines += [
            "", "Real-data winner changes relative to p=0.5, out of eight datasets:", "",
            "| Grammar | Metric | p=0.25 | p=1 | p=2 |",
            "| --- | --- | ---: | ---: | ---: |",
        ]
        for grammar in GRAMMARS:
            for metric in METRICS:
                group = [
                    row for row in rows if row["grammar"] == grammar
                    and row["metric"] == metric and row["format"] != "simulated"
                ]
                by_dataset = {}
                for row in group:
                    by_dataset.setdefault(row["dataset_id"], {})[row["p"]] = row["selected_circuit"]
                changes = [
                    sum(winners[p] != winners[0.5] for winners in by_dataset.values())
                    for p in (0.25, 1.0, 2.0)
                ]
                lines.append(f"| {grammar} | {metric} | " + " | ".join(map(str, changes)) + " |")
        lines += ["", "No-W grammar, unscaled LP-BIC at p=0.5 for W-containing truths:", ""]
        for dataset_id in ("simulated_spectrum_009", "simulated_spectrum_013"):
            match = next(
                row for row in rows if row["dataset_id"] == dataset_id
                and row["grammar"] == "no_G_no_W_relaxed"
                and row["metric"] == "lp_bic" and row["p"] == 0.5
            )
            lines.append(
                f"- {dataset_id}: {match['structure_match']}; {match['cpe_alphas']}"
            )
        lines += ["", "See the CSVs for the exact circuits, scores and all CPE alphas."]
    (OUTPUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    with PLAN.open(newline="", encoding="utf-8") as handle:
        datasets = [row for row in csv.DictReader(handle) if row["enabled"] == "1"]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    all_rows = []
    rows_by_size = {}
    for maximum_elements in (5, 6):
        rows = [
            result
            for grammar in GRAMMARS
            for dataset in datasets
            for result in _dataset_rows(dataset, grammar, maximum_elements)
        ]
        path = OUTPUT / f"p_sweep_{maximum_elements}_elements.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        all_rows.extend(rows)
        rows_by_size[maximum_elements] = rows
        print(f"{path}: {len(rows)} rows")
    missing = Counter(row["status"] for row in all_rows if row["status"] != "ok")
    _write_summary(rows_by_size, missing)
    print(f"Missing or unusable selections: {dict(missing)}")


if __name__ == "__main__":
    main()
