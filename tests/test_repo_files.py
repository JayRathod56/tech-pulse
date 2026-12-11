"""Acceptance test 3: README.md and a license are present."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_readme_present():
    readme = ROOT / "README.md"
    assert readme.is_file()
    text = readme.read_text(encoding="utf-8")
    assert "tech-pulse" in text.lower() and "pytest" in text


def test_license_present():
    lic = ROOT / "LICENSE"
    assert lic.is_file()
    assert "MIT License" in lic.read_text(encoding="utf-8")
