from pathlib import Path
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def test_readme_describes_runtime_capabilities():
    readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()

    for phrase in [
        "event ingestion",
        "event storage",
        "metric windows",
        "rule policy",
        "incident",
        "reliability report",
        "cli",
    ]:
        assert phrase in readme


def test_changelog_documents_initial_release_capabilities():
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").lower()

    for phrase in [
        "normalized observability event envelopes",
        "source-specific normalization",
        "cursor pagination",
        "burn-rate calculation",
        "policy compiler",
        "lifecycle transitions",
        "redaction helpers",
    ]:
        assert phrase in changelog


def test_pyproject_exposes_cli_entrypoint():
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    scripts = pyproject.get("project", {}).get("scripts", {})

    assert scripts["sentinelmesh"] == "sentinelmesh.cli:main"


def test_release_checklist_documents_operational_verification():
    checklist = (ROOT / "docs" / "release-checklist.md").read_text(encoding="utf-8").lower()

    for phrase in [
        "python -m pytest",
        "coverage",
        "cli entrypoint",
        "snapshots can be exported and restored",
        "sensitive report fields are redacted",
        "timestamps are normalized to utc",
    ]:
        assert phrase in checklist


def test_ci_runs_pytest_coverage_command():
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert "python -m pytest --cov=sentinelmesh --cov-report=term-missing" in workflow