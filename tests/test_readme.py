import re
from pathlib import Path


def test_readme(tmp_path):
    static = tmp_path / "static"
    static.mkdir()
    (static / "style.css").write_text("body {}")
    (static / "menu.js").write_text("menu();")
    (static / "theme.js").write_text("setTheme();")

    readme = Path(__file__).parent.parent / "README.md"
    blocks = re.findall(r"```python\n(.*?)```", readme.read_text(), re.S)
    assert blocks
    exec("\n".join(blocks), {
        "__name__": "readme",
        "__file__": str(tmp_path / "readme.py"),
    })
