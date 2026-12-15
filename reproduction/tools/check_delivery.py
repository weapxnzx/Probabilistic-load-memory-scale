"""Meaningful end-to-end checks, including a copied package outside the workspace."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from loadpaper.analysis import compare_refit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--portable", action="store_true")
    parser.add_argument("--workspace", type=Path, help="Optional independent archived-summary cross-check")
    args = parser.parse_args()
    report = {"date": "2026-11-01", "scope": "computational reproduction from processed daily curves"}
    comparisons = compare_refit(ROOT, ROOT / "outputs/results")
    assert len(comparisons.case.unique()) == 37
    assert comparisons.within_numeric_tolerance.all()
    memory = pd.read_csv(ROOT / "outputs/results/memory_refit_comparison.csv")
    assert len(memory) == 87 and memory.within_numeric_tolerance.all()
    report["refit_cases"] = 37
    report["probabilistic_model_case_metric_checks"] = len(comparisons)
    report["memory_model_case_checks"] = len(memory)
    report["max_probabilistic_relative_daily_error"] = float(comparisons.max_relative_error.max())
    report["max_memory_relative_daily_error"] = float(memory.max_relative_error.max())
    report["table_agreement"] = {}
    for name in ["table1", "table2", "table3", "table4"]:
        a = pd.read_csv(ROOT / "outputs/reference/tables" / (name+".csv"))
        b = pd.read_csv(ROOT / "outputs/results/tables" / (name+".csv"))
        pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=2e-6, atol=1e-8)
        report["table_agreement"][name] = True
    report["report_links"] = {}
    for source in ["reference", "results"]:
        folder = ROOT / "outputs" / source
        page = (folder / "report.html").read_text()
        references = re.findall(r"(?:href|src)=['\"]([^'\"]+)['\"]", page)
        assert all((folder / link).is_file() for link in references)
        report["report_links"][source] = len(references)
        assert json.loads((folder / "validation.json").read_text())["passed"]
        assert json.loads((folder / "supplementary/S3_theory_checks.json").read_text())["passed"]
    sensitivity = pd.read_csv(ROOT / "outputs/results/supplementary/S2_scenario_sensitivity.csv")
    assert sensitivity.case.nunique() == 37
    report["sensitivity_cases"] = 37
    report["sensitivity_sign_changes"] = int(sensitivity.sign_changed.sum())
    if args.workspace:
        old = pd.read_csv(args.workspace / "experiments/route_search/mechanism_summary.csv")
        new = pd.read_csv(ROOT / "outputs/reference/supplementary/S1_summary_long.csv")
        mapping = {"calendar": "calendar_G", "scale_original": "scale_on_original_G",
                   "scale_calendar": "scale_on_calendar_G", "mixed": "mixed_given_calendar_scale",
                   "quantile": "matched_QR_calendar_G"}
        checks = 0
        for label, archived in mapping.items():
            part = new[new.contrast == label]
            ref = old[old.contrast == archived]
            joined = part.merge(ref, on=["phase", "metric"], suffixes=("_new", "_old"), validate="one_to_one")
            assert len(joined) == len(part)
            assert np.allclose(joined.change, joined.source_balanced_median, rtol=1e-10, atol=1e-9)
            assert np.array_equal(joined.cuts_improved_new, joined.cuts_improved_old)
            checks += len(joined)
        report["independent_archived_summary_checks"] = checks
    if args.portable:
        temporary = Path(tempfile.mkdtemp(prefix="loadpaper_portable_"))
        try:
            package = temporary / "package"
            shutil.copytree(ROOT, package, ignore=shutil.ignore_patterns(
                ".venv", ".cache", "outputs", "results", "__pycache__", ".git", "*.zip"))
            commands = [["verify"], ["build", "--source", "reference"],
                        ["fit", "--case", "UCI-fixed_A", "--workers", "1"], ["compare"]]
            logs = []
            for command in commands:
                result = subprocess.run([sys.executable, str(package / "run.py"), *command],
                                         cwd=temporary, text=True, capture_output=True, check=True)
                logs.append({"command": command, "stdout": result.stdout.strip()})
            asset = package / "data/reference/memory_daily.csv.gz"
            original = asset.read_bytes()
            asset.write_bytes(original+b"altered-for-integrity-test")
            rejected = subprocess.run([sys.executable, str(package / "run.py"), "verify"],
                                       cwd=temporary, text=True, capture_output=True)
            assert rejected.returncode != 0 and "Missing or modified frozen assets" in rejected.stderr
            asset.write_bytes(original)
            report["portable_copy_test"] = {"passed": True, "cwd_outside_workspace": True,
                                             "original_experiments_not_copied": True,
                                             "modified_asset_rejected": True, "commands": logs}
        finally:
            shutil.rmtree(temporary)
    report["remaining"] = ["Provider-raw-file ingestion is not integrated into portable runtime.",
        "Data attribution/redistribution terms and code license need author review before public release.",
        "Windows/macOS not executed; journal layout and scientific claim review remain.",
        "QR equivalence is limited to point-model inputs; scale layer has additional explicit inputs."]
    (ROOT / "docs/VERIFICACION_ENTREGA.json").write_text(json.dumps(report, indent=2, ensure_ascii=False)+"\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
