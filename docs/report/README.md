# Technical report (LaTeX)

- Local build: `cd docs/report && latexmk -pdf main.tex` (pdfLaTeX, no `-shell-escape`).
- Figures: `python scripts/sync_report_figures.py` copies the figures from `results/` into `figures/`.
- Appendix B (`chapters/B_rules.tex`): generated from `emergency_agent/logic/rules.py`.
