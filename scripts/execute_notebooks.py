"""Execute trusted project notebooks in-process and save rich IPython outputs.

This route needs the notebooks extra but no network sockets or Jupyter server.
"""

import os
from pathlib import Path

import nbformat
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
for path in sorted((ROOT / "notebooks").glob("*.ipynb")):
    notebook = nbformat.read(path, as_version=4)
    nbformat.validate(notebook)
    InteractiveShell.clear_instance()
    shell = InteractiveShell.instance()
    count = 0
    for cell in notebook.cells:
        if cell.cell_type != "code":
            continue
        count += 1
        with capture_output(stdout=True, stderr=True, display=True) as captured:
            result = shell.run_cell(cell.source, store_history=False)
        if result.error_before_exec or result.error_in_exec:
            raise RuntimeError(
                f"{path.name}, cell {count}: {result.error_before_exec or result.error_in_exec}"
            )
        outputs = []
        if captured.stdout:
            outputs.append(nbformat.v4.new_output("stream", name="stdout", text=captured.stdout))
        if captured.stderr:
            outputs.append(nbformat.v4.new_output("stream", name="stderr", text=captured.stderr))
        for output in captured.outputs:
            outputs.append(nbformat.v4.new_output("display_data", data=output.data, metadata=output.metadata))
        cell.execution_count = count
        cell.outputs = outputs
    notebook.metadata["commonlens_execution"] = "IPython in-process; not a separate Jupyter kernel"
    nbformat.validate(notebook)
    nbformat.write(notebook, path)
    print(f"EXECUTED {path.name}: {count} cells with saved outputs", flush=True)
