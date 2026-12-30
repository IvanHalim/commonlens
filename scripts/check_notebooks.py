"""Execute notebook Python cells without optional Jupyter dependencies.

This is a CI smoke check, not a notebook renderer. Use nbclient for saved rich outputs.
"""

import contextlib
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
    notebook = json.loads(path.read_text("utf-8"))
    assert notebook["nbformat"] == 4
    namespace = {"__name__": "__notebook__"}
    executed = 0
    with contextlib.redirect_stdout(io.StringIO()):
        for index, cell in enumerate(notebook["cells"]):
            if cell["cell_type"] == "code":
                source = "".join(cell["source"])
                exec(compile(source, f"{path.name}:cell{index}", "exec"), namespace)
                executed += 1
    print(f"PASS {path.name}: {executed} executable cells")
