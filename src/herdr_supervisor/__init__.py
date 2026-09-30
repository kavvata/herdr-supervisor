"""herdr-supervisor — bootstrap tooling for Herdr agent sessions."""

from .cli import BREW_PACKAGES, HOMEBREW_INSTALL_URL, main

__version__ = "0.1.0"

__all__ = ["BREW_PACKAGES", "HOMEBREW_INSTALL_URL", "__version__", "main"]
