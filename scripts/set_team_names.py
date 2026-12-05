"""Write the team members' names into the report and the slides.

Usage:  python scripts/set_team_names.py "Nom E1" "Nom E2" "Nom E3" "Nom E4"
Updates docs/team_names.json and the name macros of docs/report/main.tex. Then:
  cd docs/report && latexmk -pdf main.tex          # report
  node docs/presentation/build_slides.js           # slides (needs: npm install pptxgenjs@3)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MACROS = ["EUn", "EDeux", "ETrois", "EQuatre"]


def main(names: list[str]) -> None:
    if len(names) != len(MACROS):
        sys.exit("give exactly 4 names, in the order E1 E2 E3 E4 (see docs/team.md)")
    (ROOT / "docs/team_names.json").write_text(
        json.dumps({f"E{i + 1}": n for i, n in enumerate(names)}, ensure_ascii=False, indent=2) + "\n")
    tex = ROOT / "docs/report/main.tex"
    text = tex.read_text(encoding="utf-8")
    for macro, name in zip(MACROS, names):
        safe = name.replace("\\", "").replace("{", "").replace("}", "")
        text = re.sub(r"\\newcommand\{\\" + macro + r"\}\{[^}]*\}",
                      lambda _m: "\\newcommand{\\" + macro + "}{" + safe + "}", text)
    tex.write_text(text, encoding="utf-8")
    print("names written to docs/team_names.json and docs/report/main.tex")


if __name__ == "__main__":
    main(sys.argv[1:])
