"""Bugs found by the GPT and Gemini reviews of 2026-12-06 (cross_check/), each checked against the code
before fixing. Every test here failed before its fix."""
import os
import sys
import tempfile

import pytest
from mcp import Client

from code_recycle import chunks, cli, embed, files, index, search, secret_check, settings
from code_recycle.server import build_server


def _build(make_tree, write_settings, tree, body):
    root = make_tree(tree)
    s = settings.load(write_settings(body))
    index.build(s, progress=lambda m: None)
    return root, s


# ---------- reuse rules ----------

def test_no_suggest_into_still_works_when_the_folder_is_reached_through_a_link(tmp_path):
    real = tmp_path / "real"
    (real / "protected").mkdir(parents=True)
    (real / "protected" / "alerts.py").write_text("def send_telegram_alert(text):\n    pass\n")
    (real / "shared").mkdir()
    (real / "shared" / "bot.py").write_text("def send_telegram_message(text):\n    pass\n")
    link = tmp_path / "link"
    try:
        os.symlink(real, link, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("this system can't make folder links")
    toml = tmp_path / "code_recycle.toml"
    toml.write_text(f'[index]\nfolders = ["{link.as_posix()}"]\nindex_path = "idx.db"\n'
                    '[rules]\nno_suggest_into = ["protected/"]\n')
    s = settings.load(toml)
    index.build(s, progress=lambda m: None)
    ans = search.search(s, "telegram", from_path=link / "protected" / "new.py")
    assert [r.path for r in ans.results] == ["protected/alerts.py"]  # the rule must not switch itself off


def test_a_protected_folder_still_gets_its_own_matches_when_many_outside_rank_higher(make_tree, write_settings, monkeypatch):
    tree = {f"other/bot{i}.py": "def telegram_telegram_telegram(text):\n    pass\n" for i in range(12)}
    tree["protected/alerts.py"] = "def send_alert(text):\n    # telegram\n    pass\n"
    root, s = _build(make_tree, write_settings, tree,
                     '[index]\nfolders = ["."]\nindex_path = "idx.db"\n[rules]\nno_suggest_into = ["protected/"]\n')
    monkeypatch.setattr(search, "POOL", 5)  # fewer candidates than outside matches, as with a big index
    ans = search.search(s, "telegram", from_path=root / "protected" / "x.py")
    assert [r.path for r in ans.results] == ["protected/alerts.py"]


# ---------- which files go in ----------

def test_a_gitignore_inside_a_sub_folder_is_honoured(make_tree, write_settings):
    make_tree({
        "repo/.gitignore": "build/\ngenerated.py\n",
        "repo/app.py": "x = 1\n",
        "repo/generated.py": "x = 2\n",
        "repo/build/out.py": "x = 3\n",
        "other/generated.py": "x = 4\n",  # the rule belongs to repo/ only
    })
    w = files.walk(settings.load(write_settings('[index]\nfolders = ["."]\n')))
    included = {rel for _, rel in w.included}
    assert "repo/app.py" in included and "other/generated.py" in included
    assert "repo/generated.py" not in included and "repo/build/out.py" not in included


@pytest.mark.skipif(sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="file permissions work differently here")
def test_one_unreadable_file_is_skipped_not_fatal(make_tree, write_settings):
    root = make_tree({"app.py": "x = 1\n", "locked.py": "x = 2\n"})
    os.chmod(root / "locked.py", 0)
    try:
        w = files.walk(settings.load(write_settings('[index]\nfolders = ["."]\n')))
    finally:
        os.chmod(root / "locked.py", 0o644)
    assert {rel for _, rel in w.included} == {"app.py"}


@pytest.mark.parametrize("name", ["prod.env", "config/.envrc", "secrets.toml", "app/secrets.yaml", "secrets.yml"])
def test_more_secret_file_names_are_never_opened(name):
    assert secret_check.is_secret_name(name)


# ---------- what goes into each piece ----------

def test_module_level_code_is_indexed_too():
    text = 'RETRY_CODES = {429, 503}\n\n\ndef fetch(url):\n    pass\n\n\nif __name__ == "__main__":\n    fetch("x")\n'
    found = "\n".join(c.text for c in chunks.python_chunks("a.py", text))
    assert "RETRY_CODES" in found and '__name__ == "__main__"' in found


def test_functions_inside_if_and_try_blocks_are_found():
    text = "try:\n    import ujson\nexcept ImportError:\n    def loads(s):\n        pass\n\nif True:\n    def dumps(o):\n        pass\n"
    names = {c.name for c in chunks.python_chunks("a.py", text) if c.kind == "function"}
    assert names == {"loads", "dumps"}


def test_dataclass_fields_are_part_of_the_class_piece():
    text = '@dataclass\nclass Order:\n    """One order."""\n    order_id: int\n    price: float = 0.0\n\n    def total(self):\n        pass\n'
    cls = [c for c in chunks.python_chunks("a.py", text) if c.kind == "class"][0]
    assert "order_id: int" in cls.text and "price: float" in cls.text


def test_a_second_url_label_adds_to_the_first_instead_of_replacing_it():
    body = ["## Topic", "- **URL:** https://one.example/a", "- **URLs:** https://two.example/b",
            "- **What it taught:** x"]
    url = chunks.research_fields(body)["url"]
    assert "one.example" in url and "two.example" in url


# ---------- errors and the experimental embeddings ----------

def test_embeddings_switched_on_without_the_extra_install_is_one_clear_line(make_tree, write_settings, monkeypatch, capsys):
    root = make_tree({"app.py": "def read_rows(path):\n    pass\n"})
    monkeypatch.chdir(root)
    toml = write_settings('[index]\nfolders = ["."]\nindex_path = "idx.db"\n')
    assert cli.main(["--settings", str(toml), "index"]) == 0
    toml.write_text(toml.read_text() + '[embeddings]\nmodel = "BAAI/bge-small-en-v1.5"\n')
    monkeypatch.setitem(sys.modules, "numpy", None)  # as if the [embed] extra was never installed
    monkeypatch.setitem(sys.modules, "fastembed", None)
    capsys.readouterr()
    assert cli.main(["--settings", str(toml), "search", "read", "rows"]) == 2
    assert capsys.readouterr().err.startswith("code-recycle: ")


def test_a_broken_secret_scanner_is_one_clear_line(make_tree, write_settings, monkeypatch, capsys):
    root = make_tree({"app.py": "x = 1\n"})
    toml = write_settings('[index]\nfolders = ["."]\nindex_path = "idx.db"\n')

    def broken(scan):
        raise secret_check.ScannerBroken("The secret scanner failed its self-check. Nothing was indexed.")
    monkeypatch.setattr(secret_check, "_canary", broken)
    assert cli.main(["--settings", str(toml), "index"]) == 2
    assert "self-check" in capsys.readouterr().err


def test_the_embedding_model_is_kept_somewhere_that_survives_a_restart(monkeypatch):
    seen = {}

    class Fake:
        def __init__(self, model_name, **kw):
            seen.update(kw)
    fake_module = type(sys)("fastembed")
    fake_module.TextEmbedding = Fake
    monkeypatch.setitem(sys.modules, "fastembed", fake_module)
    monkeypatch.delenv("FASTEMBED_CACHE_PATH", raising=False)
    embed.load_model("BAAI/bge-small-en-v1.5")
    cache = str(seen.get("cache_dir", tempfile.gettempdir()))
    assert not cache.startswith(tempfile.gettempdir())  # the temp folder is emptied on restart


# ---------- the MCP tool ----------

@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_the_tool_tells_clients_it_only_reads(make_tree, write_settings):
    make_tree({"lib/retry.py": "def retry(call):\n    pass\n"})
    p = write_settings('[index]\nfolders = ["."]\nindex_path = "idx.db"\n')
    index.build(settings.load(p), progress=lambda m: None)
    async with Client(build_server(p), raise_exceptions=True) as client:
        tool = (await client.list_tools()).tools[0]
    assert tool.annotations is not None and tool.annotations.read_only_hint is True
    assert tool.annotations.destructive_hint is False
