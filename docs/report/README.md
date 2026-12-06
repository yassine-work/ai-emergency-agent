# Technical report (LaTeX)

- Local build: `cd docs/report && latexmk -pdf main.tex` (pdfLaTeX, no `-shell-escape`).
- Overleaf: zip the `docs/report/` folder, then *New Project → Upload Project*.
  Compiler: **pdfLaTeX** (the default setting).
- Figures: `python scripts/sync_report_figures.py` copies the figures from `results/` into `figures/`.
- Numbers: all of them come from `results/` (seed 42). If you rerun the experiments, update the
  affected tables.
- Appendix B (`chapters/B_rules.tex`): generated from `emergency_agent/logic/rules.py`.
