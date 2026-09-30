# herdr-supervisor

CLI to bootstrap machines that run Herdr agent sessions.

## CLI

```console
$ uv run herdr-supervisor --help
```

### `install`

Bootstraps a Debian/Ubuntu machine:

1. Detects the distro from `/etc/os-release` and fails with a clear error on
   anything else.
2. Installs Homebrew via the official install script
   (`https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh`) when
   `brew` is not already on PATH. The script is run with
   `NONINTERACTIVE=1` — Homebrew's documented non-interactive mode — so the
   "Press RETURN to continue" prompt is answered automatically. (The
   installer may still ask for a `sudo` password to install build
   dependencies; that prompt is outside the script's control.)
3. Verifies each package in `BREW_PACKAGES` (defined near the top of
   `src/herdr_supervisor/cli.py`) with `brew info <name>` and installs only
   the names that actually resolve — unconfirmed names are reported and
   skipped, never installed blindly.

The command is idempotent: an existing Homebrew installation and already
installed packages are skipped.

```console
$ uv run herdr-supervisor install            # do it
$ uv run herdr-supervisor install --dry-run  # preview; read-only brew checks
```

Exit codes: `0` = all packages installed (or already present) ·
`1` = unsupported distro or a failed install ·
`2` = some package names could not be confirmed with `brew info` (reported,
not installed).
