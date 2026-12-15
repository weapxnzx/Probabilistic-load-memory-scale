"""Create a small team bundle, excluding environments and regenerable fit outputs."""
import argparse
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE = {".venv", ".cache", "outputs", "results", "__pycache__", ".git"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    destination = args.output.resolve() if args.output else ROOT.parent / "paper_reproducible_equipo_v0.1.zip"
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(ROOT.rglob("*")):
            relative = path.relative_to(ROOT)
            if (path.is_file() and not any(p in EXCLUDE for p in relative.parts)
                    and path.suffix not in [".zip", ".pyc"] and path.resolve() != destination):
                bundle.write(path, ROOT.name / relative)
    with zipfile.ZipFile(destination) as bundle:
        assert bundle.testzip() is None
    print(f"{destination} ({destination.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
