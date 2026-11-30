#!/usr/bin/env bash
set -Eeuo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/artigo"
if command -v tectonic >/dev/null; then
 tectonic --outdir "$ROOT/pdf" main.tex
elif command -v pdflatex >/dev/null && command -v bibtex >/dev/null; then
 pdflatex -interaction=nonstopmode -halt-on-error main.tex
 bibtex main
 pdflatex -interaction=nonstopmode -halt-on-error main.tex
 pdflatex -interaction=nonstopmode -halt-on-error main.tex
 cp main.pdf "$ROOT/pdf/main.pdf"
else
 echo 'Instale Tectonic ou TeX Live/pdflatex e BibTeX. O PDF já compilado está em pdf/.'; exit 1
fi
cp "$ROOT/pdf/main.pdf" "$ROOT/pdf/Artigo_MininetFed2_Rascunho.pdf"

cp "$ROOT/pdf/main.pdf" "$ROOT/pdf/Artigo_MininetFed2_Atualizado.pdf"
