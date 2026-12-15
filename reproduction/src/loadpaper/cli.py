import argparse
import json
from pathlib import Path
from .data import verify_assets


def main(root):
    parser = argparse.ArgumentParser(description="Portable minimal-paper reproduction")
    sub = parser.add_subparsers(dest="command", required=True)
    verify = sub.add_parser("verify", help="Check frozen assets and configured evidence")
    verify.add_argument("--source", choices=["reference", "results"], default="reference")
    fit = sub.add_parser("fit", help="Refit all seven models and the memory experiment")
    fit.add_argument("--case", action="append", help="Repeat to select cases; default all37")
    fit.add_argument("--workers", type=int, default=1)
    fit.add_argument("--force", action="store_true")
    build = sub.add_parser("build", help="Export four tables, two figures and supplementary evidence")
    build.add_argument("--source", choices=["reference", "results"], default="reference")
    build.add_argument("--output", type=Path)
    compare = sub.add_parser("compare", help="Compare refitted daily losses with frozen reference")
    sensitivity = sub.add_parser("sensitivity", help="Rescore fitted models with2048 scenarios and seed123")
    sensitivity.add_argument("--case", action="append")
    sensitivity.add_argument("--workers", type=int, default=1)
    reproduce = sub.add_parser("reproduce", help="Verify, refit, export and compare all cases")
    reproduce.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    verify_assets(root)
    if args.command == "verify":
        from .analysis import validate
        result = validate(root, args.source)
        output = root / "outputs" / args.source
        output.mkdir(parents=True, exist_ok=True)
        (output / "validation.json").write_text(json.dumps(result, indent=2)+"\n")
        print(json.dumps({"passed": result["passed"], "cases": len(result["cases"]),
                          "frozen_files": result["frozen_files_checked"]}))
    elif args.command == "fit":
        from .fit import fit
        if args.workers < 1:
            parser.error("workers must be positive")
        fit(root, args.case, args.workers, args.force)
    elif args.command == "build":
        from .report import build
        build(root, args.source, args.output)
    elif args.command == "sensitivity":
        from .sensitivity import run
        if args.workers < 1:
            parser.error("workers must be positive")
        run(root, args.case, args.workers)
    elif args.command == "compare":
        from .analysis import compare_refit
        result = compare_refit(root, root / "outputs/results")
        if result.empty:
            raise ValueError("No fitted cases available")
        print(json.dumps({"rows": len(result), "all_within_tolerance": bool(result.within_numeric_tolerance.all())}))
        if not result.within_numeric_tolerance.all():
            raise SystemExit(1)
    else:
        from .fit import fit
        from .report import build
        from .analysis import compare_refit
        from .sensitivity import run as rescore_sensitivity
        fit(root, workers=args.workers)
        rescore_sensitivity(root, workers=args.workers)
        build(root, "results", None)
        result = compare_refit(root, root / "outputs/results")
        print(json.dumps({"all_within_tolerance": bool(result.within_numeric_tolerance.all())}))
        if not result.within_numeric_tolerance.all():
            raise SystemExit(1)
