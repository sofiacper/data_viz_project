"""Merge the numbered notebooks into the single analysis.ipynb the brief asks for.

    python merge_notebooks.py            -> analysis.ipynb (keeps outputs)

Run all notebooks first (Kernel > Restart & Run All) so the outputs are current.
"""
from pathlib import Path
import nbformat

HERE = Path(__file__).parent
parts = sorted(HERE.glob("0[1-9]_*.ipynb"))
merged = nbformat.v4.new_notebook()
merged.metadata = nbformat.read(parts[0], as_version=4).metadata
merged.cells.append(nbformat.v4.new_markdown_cell(
    "# Chicago Crime Visual Analytics — analytical process\n"
    "Merged from: " + ", ".join(p.stem for p in parts)))
for i, p in enumerate(parts):
    nb = nbformat.read(p, as_version=4)
    cells = nb.cells
    if i > 0:  # drop repeated setup / legend cells of later notebooks
        cells = [c for c in cells if not (c.cell_type == "code" and "import chicago_helpers as H" in c.source
                                          and "%pip" in c.source)
                 and not (c.cell_type == "markdown" and c.source.startswith("> **How to read"))]
    merged.cells.extend(cells)
nbformat.write(merged, HERE / "analysis.ipynb")
print(f"analysis.ipynb written ({len(merged.cells)} cells from {len(parts)} notebooks)")
