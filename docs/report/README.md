# Rapport technique (LaTeX)

- Compilation locale : `cd docs/report && latexmk -pdf main.tex` (pdfLaTeX, sans `-shell-escape`).
- Overleaf : compresser le dossier `docs/report/` en zip, puis *New Project → Upload Project*.
  Compilateur : **pdfLaTeX** (réglage par défaut).
- Figures : `python scripts/sync_report_figures.py` recopie les figures de `results/` dans `figures/`.
- Chiffres : tous proviennent de `results/` (graine 42). Si vous relancez les expériences, mettez à jour
  les tableaux concernés.
- Annexe B (`chapters/B_regles.tex`) : générée depuis `emergency_agent/logic/rules.py`.
