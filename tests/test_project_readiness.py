from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_project_has_expected_runtime_files():
    assert (ROOT / "pyproject.toml").exists()
    assert (ROOT / "Dockerfile").exists()
    assert (ROOT / ".dockerignore").exists()
    assert (ROOT / "README.md").exists()


def test_project_has_plural_tests_directory():
    assert (ROOT / "tests").is_dir()


def test_project_has_ci_workflow():
    assert (ROOT / ".github" / "workflows" / "ci.yml").exists()


def test_project_has_documented_major_subsystems():
    docs = (ROOT / "docs" / "silver-readiness.md").read_text(encoding="utf-8")

    for phrase in [
        "Ingestion",
        "Event storage",
        "Metric windows",
        "Rule policy",
        "Incident",
        "Reliability reports",
        "Local CLI",
    ]:
        assert phrase in docs


def test_dockerignore_does_not_exclude_git_directory():
    dockerignore = (ROOT / ".dockerignore").read_text(encoding="utf-8")

    forbidden_patterns = {
        ".git",
        ".git/",
        "**/.git",
        "**/.git/",
    }

    active_lines = {
        line.strip()
        for line in dockerignore.splitlines()
        if line.strip() and not line.strip().startswith("#")
    }

    assert forbidden_patterns.isdisjoint(active_lines)