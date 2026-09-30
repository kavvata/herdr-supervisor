"""Command line interface for herdr-supervisor.

``herdr-supervisor install`` bootstraps a Debian/Ubuntu machine:

1. Verifies the distro from ``/etc/os-release`` (clear error otherwise).
2. Installs Homebrew via the official install script when ``brew`` is not
   already on PATH. The script is run non-interactively with
   ``NONINTERACTIVE=1`` (Homebrew's documented non-interactive mode, which
   answers the "Press RETURN to continue" prompt).
3. Verifies each package in :data:`BREW_PACKAGES` with ``brew info <name>``
   and installs **only** the names that actually resolve.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request

__all__ = ["BREW_PACKAGES", "HOMEBREW_INSTALL_URL", "main"]

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Official Homebrew install script (the stable "HEAD" URL used in the docs).
HOMEBREW_INSTALL_URL = (
    "https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh"
)

# Brew packages the ``install`` subcommand should ensure are installed.
#
# STATUS: all three names were CONFIRMED to resolve (homebrew-core formulas)
# via ``brew info`` in the authoring environment. The CLI nevertheless
# re-verifies every name with ``brew info`` at runtime and never installs a
# name it could not confirm.
BREW_PACKAGES: list[str] = [
    "herdr",
    "hermes-agent",
    "pi-coding-agent",
]

# Homebrew prefixes on Linux, checked after a fresh install so ``brew`` can
# be used in the same run (before any shell rc file is reloaded).
_HOMEBREW_LINUX_PREFIXES = ("/home/linuxbrew/.linuxbrew", "/opt/homebrew")

_OS_RELEASE_PATH = "/etc/os-release"
_SUPPORTED_DISTROS = ("debian", "ubuntu")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _log(msg: str = "") -> None:
    print(msg, flush=True)


def _brew_env() -> dict[str, str]:
    """Environment for brew calls: no auto-update, no env hints."""
    env = dict(os.environ)
    env.setdefault("HOMEBREW_NO_AUTO_UPDATE", "1")
    env.setdefault("HOMEBREW_NO_ENV_HINTS", "1")
    return env


def _run(
    cmd: list[str],
    *,
    capture: bool = False,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    _log(f"$ {' '.join(cmd)}")
    return subprocess.run(cmd, text=True, capture_output=capture, env=env)


def read_os_release(path: str | None = None) -> dict[str, str]:
    """Parse ``/etc/os-release`` into a dict (``KEY=VALUE``, quotes stripped)."""
    path = path or _OS_RELEASE_PATH
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        raise RuntimeError(f"cannot read {path}: {exc}") from exc
    data: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        data[key.strip()] = value.strip().strip('"')
    return data


def supported_distro(path: str | None = None) -> str | None:
    """Return ``"debian"``/``"ubuntu"`` if the host matches (ID first, then ID_LIKE)."""
    release = read_os_release(path)
    exact = release.get("ID", "").lower()
    if exact in _SUPPORTED_DISTROS:
        return exact
    like = [part.strip().lower() for part in release.get("ID_LIKE", "").split()]
    for distro in like:
        if distro in _SUPPORTED_DISTROS:
            return distro
    return None


def find_brew() -> str | None:
    """Locate ``brew``: PATH first, then the well-known Linux prefixes."""
    brew = shutil.which("brew")
    if brew:
        return brew
    for prefix in _HOMEBREW_LINUX_PREFIXES:
        candidate = os.path.join(prefix, "bin", "brew")
        if os.path.isfile(candidate):
            return candidate
    return None


# ---------------------------------------------------------------------------
# Install steps
# ---------------------------------------------------------------------------


def ensure_homebrew(*, dry_run: bool = False) -> str | None:
    """Ensure Homebrew is installed; return the ``brew`` path (or None).

    In ``--dry-run`` mode with no existing brew, returns None instead of
    touching the system.
    """
    brew = find_brew()
    if brew:
        _log(f"[skip] brew already on PATH ({brew}) — skipping Homebrew install.")
        return brew

    if dry_run:
        _log(
            f"[dry-run] would install Homebrew non-interactively (NONINTERACTIVE=1) "
            f"from {HOMEBREW_INSTALL_URL}"
        )
        return None

    _log(f"Homebrew not found. Installing from {HOMEBREW_INSTALL_URL} ...")
    fd, script = tempfile.mkstemp(suffix=".sh")
    os.close(fd)
    try:
        urllib.request.urlretrieve(HOMEBREW_INSTALL_URL, script)
        # NONINTERACTIVE=1 is the non-interactive mode documented by Homebrew:
        # it answers the "Press RETURN to continue" prompt for us. (Piping
        # `yes` would also work, but NONINTERACTIVE is the official switch.)
        # Note: the installer may still ask for a sudo password to install
        # build dependencies — that prompt is outside the script's control.
        env = dict(os.environ, NONINTERACTIVE="1")
        proc = _run(["/bin/bash", script], env=env)
    finally:
        os.unlink(script)
    if proc.returncode != 0:
        raise RuntimeError("Homebrew install script failed; see output above.")

    brew = find_brew()
    if not brew:
        raise RuntimeError(
            "Homebrew install finished, but `brew` was not found on PATH or in "
            f"{', '.join(_HOMEBREW_LINUX_PREFIXES)}. Add its bin directory to "
            "PATH and rerun."
        )
    return brew


def package_confirmed(brew: str, name: str) -> bool:
    """True when ``brew info <name>`` resolves to a formula or cask."""
    proc = _run([brew, "info", name], capture=True, env=_brew_env())
    if proc.returncode != 0:
        return False
    combined = (proc.stdout or "") + (proc.stderr or "")
    return "No available formula" not in combined and "No Cask" not in combined


def package_installed(brew: str, name: str) -> bool:
    """True when the package is already installed (idempotency check)."""
    proc = _run([brew, "list", "--versions", name], capture=True, env=_brew_env())
    return proc.returncode == 0


def install_package(brew: str, name: str, *, dry_run: bool) -> bool:
    if dry_run:
        _log(f"  [dry-run] would run: brew install {name}")
        return True
    proc = _run([brew, "install", name], env=_brew_env())
    return proc.returncode == 0


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def cmd_install(args: argparse.Namespace) -> int:
    distro = supported_distro()
    if distro is None:
        _log("ERROR: `herdr-supervisor install` only supports Debian and Ubuntu.")
        _log(f"Detected OS (from {_OS_RELEASE_PATH}) is not debian/ubuntu.")
        return 1
    _log(f"Target distro: {distro}")

    try:
        brew = ensure_homebrew(dry_run=args.dry_run)
    except RuntimeError as exc:
        _log(f"ERROR: {exc}")
        return 1

    results: dict[str, list[str]] = {
        "installed": [],
        "already": [],
        "unconfirmed": [],
        "failed": [],
    }

    for name in BREW_PACKAGES:
        _log(f"--- {name} ---")
        if brew is None:
            _log("  [dry-run] brew not present yet — name will be verified at real install time.")
            results["installed"].append(name)
            continue
        if not package_confirmed(brew, name):
            _log(
                f"  [UNCONFIRMED] `brew info {name}` did not resolve; "
                "skipping (never install blindly)."
            )
            results["unconfirmed"].append(name)
            continue
        _log("  [CONFIRMED] name resolves in brew.")
        if package_installed(brew, name):
            _log("  [skip] already installed (idempotent).")
            results["already"].append(name)
            continue
        if install_package(brew, name, dry_run=args.dry_run):
            results["installed"].append(name)
        else:
            _log(f"  [FAILED] brew install {name} returned a non-zero exit code.")
            results["failed"].append(name)

    _log("")
    _log("Summary:")
    _log(f"  installed:      {', '.join(results['installed']) or '-'}")
    _log(f"  already present:{' ' * 2}{', '.join(results['already']) or '-'}")
    _log(f"  unconfirmed:    {', '.join(results['unconfirmed']) or '-'}")
    _log(f"  failed:         {', '.join(results['failed']) or '-'}")
    if results["unconfirmed"]:
        _log(
            "NOTE: unconfirmed names were NOT installed. Update BREW_PACKAGES "
            "in src/herdr_supervisor/cli.py once the correct formula/cask "
            "names are known."
        )

    if results["failed"]:
        return 1
    if results["unconfirmed"]:
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="herdr-supervisor",
        description="Bootstrap and supervise Herdr agent sessions.",
    )
    sub = parser.add_subparsers(dest="command", metavar="<command>")

    install_p = sub.add_parser(
        "install",
        help="bootstrap a Debian/Ubuntu machine (Homebrew + agent tooling)",
        description=(
            "Detect Debian/Ubuntu via /etc/os-release, install Homebrew if "
            "brew is not on PATH (non-interactively), then verify each "
            "package in BREW_PACKAGES with `brew info` and install the "
            "confirmed ones. Idempotent: existing brew/packages are skipped."
        ),
    )
    install_p.add_argument(
        "--dry-run",
        action="store_true",
        help="show what would be done without installing anything "
        "(read-only `brew info`/`brew list` checks still run when brew exists)",
    )
    install_p.set_defaults(func=cmd_install)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 1
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
