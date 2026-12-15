# Temporal Memory, Calendar Representation, and Conditional Error Scaling for Probabilistic Electric Load Curves

Companion code, processed daily load curves, frozen reference outputs, and LaTeX manuscript sources for:

> **Temporal Memory, Calendar Representation, and Conditional Error Scaling for Probabilistic Electric Load Curves**  
> Eliseo Sarmiento, David Zaleta, Zaid Soto, Hugo Hernández, Leonardo Rivera, Alin Carsteanu

---

## Repository Structure

```text
probabilistic-load-curves/
├── README.md                    # This file
├── LICENSE                      # Code license and data attribution notice
├── .gitignore
├── .github/workflows/
│   └── validate.yml             # Automated verification and single-cut refit CI
├── reproduction/                # Autonomous model training, scoring, and audit package
│   ├── run.py                   # Portable CLI entry point (no package install needed)
│   ├── requirements.txt         # Pinned Python 3.12 dependencies
│   ├── config/protocol.json     # All 37 cuts (29 development + 8 additional), seeds, models
│   ├── data/
│   │   ├── manifest.json        # SHA-256 manifest for all 52 frozen assets
│   │   ├── DATA_DICTIONARY.txt  # Units, conventions, and archive structure
│   │   ├── processed/           # Processed daily 24h load curves (.npz)
│   │   ├── reference/           # Frozen daily test losses for all 37 cuts + memory study
│   │   └── provenance/          # Ingestion audit scripts and selection metadata
│   ├── src/loadpaper/           # Core standalone implementation (Ridge, OOF, PCA, scale, QR-ECC)
│   ├── docs/                    # Validation status and protocol documentation
│   └── tools/                   # Packaging and delivery verification helpers
└── manuscript/                  # Self-contained LaTeX paper and asset rebuild pipeline
    ├── main.tex                 # Main LaTeX manuscript
    ├── main.pdf                 # Compiled PDF
    ├── results_macros.tex       # Auto-generated numerical macros from frozen CSVs
    ├── rebuild_assets.py        # Regenerates figures (PDF/PNG/SVG), tables, and macros
    ├── build_references.py      # Regenerates references.tex / references.bib from verified metadata
    ├── validate_manuscript.py   # Audits compiled PDF tables against CSV sources
    ├── compile.sh               # Builds main.pdf via tectonic or pdflatex
    ├── data/                    # Frozen summary CSV snapshot used by manuscript scripts
    ├── figures/                 # Vector PDF, editable SVG, and PNG figures
    ├── tables/                  # Generated LaTeX tables
    └── provenance/              # Reference DOI verification and revision manifests
```

---

## Quick Start

### 1. Setup Python Environment (Python 3.12)

**Linux / macOS:**
```bash
cd reproduction
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
cd reproduction
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Fast Verification & Report Build (from Frozen Reference Losses)

```bash
cd reproduction
.venv/bin/python run.py verify
.venv/bin/python run.py build --source reference
```

### 3. Full Computational Reproduction (Refit All 37 Cuts from Processed Curves)

```bash
cd reproduction
.venv/bin/python run.py reproduce --workers 4
```

This verifies all 52 frozen asset hashes, refits the 7 probabilistic models across all 37 cuts (`29` development + `8` additional), repeats the 3-design memory ablation (`A12`, `A29`, `A53`) across the 29 development cuts, computes Monte Carlo sensitivity (`2048` scenarios, seed `123`), rebuilds tables/figures, and checks daily loss agreement against the frozen reference.

To run a fast single-cut sanity check:
```bash
.venv/bin/python run.py fit --case UCI-fixed_A --workers 1
.venv/bin/python run.py compare
```

### 4. Rebuild Manuscript Figures, Tables, and PDF

```bash
cd manuscript
python rebuild_assets.py
python build_references.py
bash compile.sh
python validate_manuscript.py
```

---

## Data Sources & Attribution

Processed daily curves in `reproduction/data/processed/` derive from five public data families (see `reproduction/data/DATA_DICTIONARY.txt` and `manuscript/references.bib` for full details):

1. **OPSD (AT, BE, CH, CZ, ES, FR):** Open Power System Data — Time series data package (`https://data.open-power-system-data.org/time_series/`).
2. **AEMO-SA:** Australian Energy Market Operator — NEM aggregated price and demand (`https://www.aemo.com.au/`).
3. **NESO-GB:** National Energy System Operator — Historic demand data (`https://www.neso.energy/data-portal/historic-demand-data`).
4. **GEFCom2014:** Global Energy Forecasting Competition 2014 load track (Hong et al., 2016).
5. **UCI ElectricityLoadDiagrams20112014:** UCI Machine Learning Repository (Trindade, 2015, fixed 156-consumer cohort).
