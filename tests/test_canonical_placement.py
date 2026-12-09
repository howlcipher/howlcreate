"""Tests for canonical HowlProject placement and offline consumer continuity."""

import importlib.util
import json
from pathlib import Path
import subprocess
import sys


def test_canonical_marker_active_and_legacy_roadmap_retired():
    repo_root = Path(__file__).resolve().parent.parent
    marker = repo_root / ".howlproject"
    assert marker.is_file()
    assert not marker.is_symlink()
    assert marker.read_bytes() == b"howlcreate\n"
    assert not (repo_root / "ROADMAP.md").exists()


def test_sections_migration_roundtrip_if_howlproject_installed(tmp_path: Path):
    spec = importlib.util.find_spec("howlproject")
    if spec is None or spec.origin is None:
        return
    exporter = spec.origin
    ws = tmp_path / "ws"
    ws.mkdir()
    subprocess.run(["git", "-C", str(ws), "init", "-q"], check=True)
    (ws / "workspace.json").write_text(
        json.dumps({"schema": "howlproject.workspace/v1", "id": "example", "revision": 1, "projects": ["howlcreate"]}),
        encoding="utf-8",
    )
    proj_dir = ws / "projects" / "howlcreate"
    proj_dir.mkdir(parents=True)
    (proj_dir / "project.json").write_text(
        json.dumps({"schema": "howlproject.project/v1", "id": "howlcreate", "revision": 1, "title": "HowlCreate"}),
        encoding="utf-8",
    )
    (proj_dir / "plan.json").write_text(
        json.dumps({"schema": "howlproject.plan/v2", "id": "howlcreate", "revision": 1, "milestones": ["p1", "p2", "p3"], "tasks": []}),
        encoding="utf-8",
    )
    subprocess.run(["git", "-C", str(ws), "add", "."], check=True)
    subprocess.run(
        [
            "git", "-C", str(ws),
            "-c", "user.name=CI", "-c", "user.email=ci@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qm", "init",
        ],
        check=True,
    )
    rev = subprocess.check_output(["git", "-C", str(ws), "rev-parse", "HEAD"], text=True).strip()
    subprocess.run(
        [sys.executable, "-I", exporter, "publish", "--workspace", str(ws), "--revision", rev, "--expect", "unpublished", "--apply"],
        check=True, capture_output=True,
    )
    res = subprocess.run(
        [sys.executable, "-I", exporter, "export", "--workspace", str(ws), "--revision", rev, "--project", "howlcreate"],
        check=True, capture_output=True, text=True,
    )
    doc = json.loads(res.stdout)
    assert doc["published"] is True
    assert doc["project"]["id"] == "howlcreate"
    assert doc["plan"]["milestones"] == ["p1", "p2", "p3"]
