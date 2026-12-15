#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
if command -v tectonic >/dev/null 2>&1; then
  tectonic --untrusted --keep-logs main.tex
elif command -v pdflatex >/dev/null 2>&1; then
  pdflatex -interaction=nonstopmode -halt-on-error -no-shell-escape main.tex
  pdflatex -interaction=nonstopmode -halt-on-error -no-shell-escape main.tex
else
  echo "Install Tectonic or a TeX distribution, or upload this folder to Overleaf." >&2
  exit 1
fi
