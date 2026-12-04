from pathlib import Path


def pytest_sessionstart():
    root = Path(__file__).resolve().parents[1]
    scratch = root / ".scratch"
    if scratch.is_symlink() or (scratch / "pytest").is_symlink():
        raise RuntimeError("refusing redirected test scratch directory")
    scratch.mkdir(mode=0o700, exist_ok=True)
