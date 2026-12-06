"""Build docs/presentation/soutenance.html: one self-contained file (reveal.js + three.js inlined).

The page works offline (no CDN), which matters on the defense day.

Usage:
    npm install --prefix /tmp/web reveal.js@5 three@0.149.0
    python docs/presentation/web/build_html.py /tmp/web/node_modules

three@0.149 is pinned because it is the last release that ships the classic build/three.min.js
(global THREE), which can be inlined in a plain <script> tag.
Member names come from docs/team_names.json (see scripts/set_team_names.py).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "template.html"
OUT = HERE.parent / "soutenance.html"
NAMES = HERE.parent.parent / "team_names.json"


def short(name: str) -> str:
    """'Yassine TRABELSI' -> 'Y. TRABELSI'."""
    parts = name.split()
    return f"{parts[0][0]}. {' '.join(parts[1:])}" if len(parts) > 1 else name


def js(path: Path) -> str:
    # an inlined script must never contain a literal closing script tag
    return path.read_text(encoding="utf-8").replace("</script", "<\\/script")


def main(modules: Path) -> None:
    html = TEMPLATE.read_text(encoding="utf-8")
    names = json.loads(NAMES.read_text(encoding="utf-8"))
    for key, name in names.items():
        html = html.replace("{{" + key + "}}", name)
        chip = f'<div class="chip"><b>{key}</b>{short(name)}</div>'
        html = html.replace("{{CHIP:" + key + "}}", chip)
    left = re.findall(r"\{\{[^}]+\}\}", html)
    if left:
        raise SystemExit(f"unreplaced placeholders: {sorted(set(left))}")

    reveal = modules / "reveal.js"
    parts = {
        "/*__REVEAL_CSS__*/": (reveal / "dist" / "reset.css").read_text(encoding="utf-8")
        + (reveal / "dist" / "reveal.css").read_text(encoding="utf-8"),
        "/*__REVEAL_JS__*/": js(reveal / "dist" / "reveal.js"),
        "/*__NOTES_JS__*/": js(reveal / "plugin" / "notes" / "notes.js"),
        "/*__THREE_JS__*/": js(modules / "three" / "build" / "three.min.js"),
    }
    for marker, content in parts.items():
        if marker not in html:
            raise SystemExit(f"marker {marker} missing from template")
        html = html.replace(marker, content)
    OUT.write_text(html, encoding="utf-8")
    print(f"written {OUT} ({OUT.stat().st_size / 1024:.0f} KiB)")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
