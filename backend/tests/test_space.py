"""The free Hugging Face deployment: the private bundle and the public Gradio Space's files."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("make_space", ROOT / "deploy" / "huggingface" / "make_space.py")
make_space = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_space)


def test_requirements_pin_everything_once_with_cpu_torch():
    reqs = make_space.requirements()
    assert reqs[0] == "--extra-index-url https://download.pytorch.org/whl/cpu"
    pins = reqs[1:]
    assert all("==" in r for r in pins)
    names = [r.split("==")[0].split("[")[0].lower() for r in pins]
    assert len(names) == len(set(names))
    for needed in ("torch", "fastapi", "alembic", "psycopg", "transformers", "uvicorn"):
        assert needed in names
    # ZeroGPU refuses torch versions it does not support; gradio[mcp] needs an older pydantic.
    assert {"torch==2.13.0", "torchvision==0.28.0", "pydantic==2.12.5"} <= set(pins)


def test_space_files_hold_no_code(tmp_path):
    make_space.build_space(tmp_path, "someone/liversira-bundle", "0123abcd")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["README.md", "app.py", "requirements.txt", "space.json"]
    assert json.loads((tmp_path / "space.json").read_text()) == {"bundle": "someone/liversira-bundle",
                                                                 "revision": "0123abcd"}
    readme = (tmp_path / "README.md").read_text()
    assert readme.startswith("---\n") and "sdk: gradio" in readme and f"sdk_version: {make_space.GRADIO_VERSION}" in readme
    assert 'python_version: "3.12"' in readme


def test_bundle_skips_what_the_models_do_not_need():
    names = ["src", "models", "notebooks", "tests", "data", ".git", ".github", "x.egg-info", "results"]
    assert make_space._ignore_ml(str(ROOT / "ml"), names) == {"notebooks", "tests", "data", ".git", ".github",
                                                              "x.egg-info"}
    # Below the top level only caches are skipped: a package may have its own "data" folder.
    assert make_space._ignore_ml(str(ROOT / "ml" / "src"), ["data", "__pycache__"]) == {"__pycache__"}
