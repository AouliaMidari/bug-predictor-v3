"""Test de tools/git_risk.py sur un dépôt Git temporaire (nécessite git)."""

import os
import subprocess
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import git_risk  # noqa: E402


def _git(repo, *args):
    subprocess.run(
        ["git", "-C", repo, "-c", "user.name=T", "-c", "user.email=t@t", *args], check=True, capture_output=True
    )


def test_collect_ranks_frequently_fixed_file_first():
    try:
        subprocess.run(["git", "--version"], check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git indisponible")
    with tempfile.TemporaryDirectory() as repo:
        _git(repo, "init", "-q")
        for name in ("a.py", "b.py"):
            open(os.path.join(repo, name), "w").write("x = 1\n")
        _git(repo, "add", ".")
        _git(repo, "commit", "-qm", "init")
        for i in range(3):
            open(os.path.join(repo, "a.py"), "a").write(f"# {i}\n")
            _git(repo, "add", ".")
            _git(repo, "commit", "-qm", f"fix bug {i}")
        df = git_risk.collect(repo)
        assert list(df["fichier"]) == ["a.py", "b.py"]
        assert df.loc[0, "fix_commits"] == 3 and df.loc[1, "fix_commits"] == 0
        assert df["risque_historique"].between(0, 100).all()
