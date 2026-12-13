#!/usr/bin/env python3
"""Runtime bootstrap shared by the CLI scripts.

Two jobs, both idempotent and quiet on success:

1. Make `google.genai` importable. If the running interpreter cannot import it,
   create a skill-local `.venv`, install `google-genai` there, and re-exec the
   caller with that interpreter. This is what lets the skill work on a fresh
   machine without the agent running install commands by hand.
2. Find the API key: environment first, then the usual env files. A key found in
   a file is exported into `os.environ` so the SDK picks it up.

Nothing here prints secrets. Key files are written with mode 600.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
VENV = SKILL_DIR / ".venv"
VENV_PY = VENV / "bin" / "python"
KEY_VARS = ("GEMINI_API_KEY", "GOOGLE_API_KEY")
CONFIG_DIR = Path.home() / ".config" / "bits-narasi"
SAVED_KEY_FILE = CONFIG_DIR / ".env"
_REEXEC = "BITS_NARASI_REEXEC"


def key_files() -> list[Path]:
    """Where a key may live, most specific first."""
    return [Path.cwd() / ".env", SAVED_KEY_FILE, Path.home() / ".env"]


def parse_env_file(path: Path) -> dict[str, str]:
    """Read simple KEY=VALUE lines, tolerating `export` and quotes."""
    found: dict[str, str] = {}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError:
        return found
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name = name.strip().removeprefix("export ").strip()
        value = value.strip().strip("'\"")
        if name and value:
            found[name] = value
    return found


def find_key() -> tuple[str | None, str]:
    """Return (key, source). Never logs the key itself."""
    for var in KEY_VARS:
        if value := os.environ.get(var, "").strip():
            return value, f"environment {var}"
    for path in key_files():
        values = parse_env_file(path)
        for var in KEY_VARS:
            if value := values.get(var, "").strip():
                return value, str(path)
    return None, "not found"


def export_key() -> str | None:
    """Put a discovered key into the environment. Returns the source label."""
    key, source = find_key()
    if key is None:
        return None
    for var in KEY_VARS:
        os.environ.setdefault(var, key)
    return source


def save_key(key: str) -> Path:
    """Persist a key for later runs, readable only by the owner."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    SAVED_KEY_FILE.write_text(f"GEMINI_API_KEY={key}\n", encoding="utf-8")
    SAVED_KEY_FILE.chmod(0o600)
    return SAVED_KEY_FILE


def _importable(python: str) -> bool:
    probe = [python, "-c", "import google.genai"]
    try:
        return subprocess.run(probe, capture_output=True).returncode == 0
    except OSError:
        return False


def ensure_genai() -> None:
    """Guarantee that `import google.genai` works in the current process."""
    try:
        import google.genai  # noqa: F401

        return
    except ImportError:
        pass

    if os.environ.get(_REEXEC) == "1":
        sys.exit(
            "FAIL: google-genai is still not importable after the install "
            f"attempt in {VENV}. Remove that directory and retry, or install "
            "the package into the interpreter you are using."
        )

    python = str(VENV_PY)
    if not VENV_PY.exists():
        print(f"setup: creating {VENV}", file=sys.stderr)
        VENV.parent.mkdir(parents=True, exist_ok=True)
        made = _make_venv()
        if not made:
            sys.exit(
                "FAIL: could not create a Python venv. Install python3-venv, or "
                "run: pip install google-genai"
            )

    if not _importable(python):
        print("setup: installing google-genai into the skill venv", file=sys.stderr)
        result = _install_genai(python)
        if result.returncode != 0:
            sys.exit(
                "FAIL: installing google-genai failed:\n"
                + (result.stderr or result.stdout)[-800:]
            )

    env = dict(os.environ, **{_REEXEC: "1"})
    os.execve(python, [python, str(Path(sys.argv[0]).resolve()), *sys.argv[1:]], env)


def _make_venv() -> bool:
    """Prefer uv when present because it is much faster, else stdlib venv."""
    if uv := shutil.which("uv"):
        if subprocess.run([uv, "venv", "--quiet", str(VENV)]).returncode == 0:
            return True
    return (
        subprocess.run(
            [sys.executable, "-m", "venv", str(VENV)], capture_output=True
        ).returncode
        == 0
    )


def have_ffprobe() -> bool:
    return shutil.which("ffprobe") is not None


def _install_genai(python: str) -> subprocess.CompletedProcess:
    """Install google-genai. `uv venv` ships no pip, so prefer uv when present."""
    if uv := shutil.which("uv"):
        return subprocess.run(
            [uv, "pip", "install", "--quiet", "--python", python, "google-genai>=3.0"],
            capture_output=True,
            text=True,
        )
    return subprocess.run(
        [python, "-m", "pip", "install", "--quiet", "google-genai>=3.0"],
        capture_output=True,
        text=True,
    )
