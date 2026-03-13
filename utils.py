"""
utils.py
========
Utility helpers for the File Integrity Checker.

Responsibilities
----------------
- Compute SHA-256 hash of any file efficiently (chunk-based reading
  so large files don't exhaust memory).
- Provide small console-output helpers (banners, coloured status lines).
"""

import hashlib
import os
import sys
import time


# ─────────────────────────────────────────────
#  HASHING
# ─────────────────────────────────────────────

# Read the file in 64 KB chunks — safe for very large files
_CHUNK_SIZE = 65_536  # 64 KB


def compute_sha256(file_path: str) -> str:
    """
    Compute and return the SHA-256 hex-digest of the file at *file_path*.

    Uses chunked reading so the entire file is never loaded into RAM at once,
    making it suitable for arbitrarily large files.

    Parameters
    ----------
    file_path : str
        Absolute or relative path to the file.

    Returns
    -------
    str
        64-character lowercase hex string (SHA-256 digest).

    Raises
    ------
    FileNotFoundError
        If *file_path* does not exist or is not a regular file.
    PermissionError
        If the process lacks read permission for the file.
    """
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"File not found: '{file_path}'")

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as f:
        while chunk := f.read(_CHUNK_SIZE):
            sha256.update(chunk)

    return sha256.hexdigest()


def file_info(file_path: str) -> dict:
    """
    Return a dict with basic metadata about *file_path*.

    Keys: name, size_bytes, size_human, modified_at
    """
    stat   = os.stat(file_path)
    size   = stat.st_size
    mtime  = time.strftime(
        "%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime)
    )
    return {
        "name"        : os.path.basename(file_path),
        "size_bytes"  : size,
        "size_human"  : _human_size(size),
        "modified_at" : mtime,
    }


def _human_size(size_bytes: int) -> str:
    """Convert a raw byte count to a human-readable string (KB / MB / GB)."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


# ─────────────────────────────────────────────
#  CONSOLE OUTPUT HELPERS
# ─────────────────────────────────────────────

# ANSI colour codes (fall back gracefully on Windows without VT support)
class _Colours:
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    GREEN  = "\033[92m"
    RED    = "\033[91m"
    YELLOW = "\033[93m"
    CYAN   = "\033[96m"
    WHITE  = "\033[97m"

# Enable ANSI on Windows 10+
if sys.platform == "win32":
    import ctypes
    try:
        kernel32 = ctypes.windll.kernel32                   # type: ignore[attr-defined]
        kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
    except Exception:
        pass  # Older Windows — colours just won't show; no crash


def print_banner() -> None:
    """Print a welcome banner."""
    c = _Colours
    print(c.CYAN + c.BOLD)
    print("╔══════════════════════════════════════════════════════════╗")
    print("║         FILE INTEGRITY CHECKER — BLOCKCHAIN LEDGER       ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print(c.RESET)


def print_success(msg: str) -> None:
    c = _Colours
    print(f"\n  {c.GREEN}✔  {msg}{c.RESET}")


def print_error(msg: str) -> None:
    c = _Colours
    print(f"\n  {c.RED}✘  {msg}{c.RESET}")


def print_warning(msg: str) -> None:
    c = _Colours
    print(f"\n  {c.YELLOW}⚠  {msg}{c.RESET}")


def print_info(msg: str) -> None:
    c = _Colours
    print(f"\n  {c.CYAN}ℹ  {msg}{c.RESET}")


def print_section(title: str) -> None:
    """Print a section divider with a title."""
    c = _Colours
    print(f"\n{c.WHITE}{c.BOLD}─── {title} {'─' * (50 - len(title))}{c.RESET}")


def prompt(msg: str) -> str:
    """Thin wrapper around input() that adds a consistent arrow prompt."""
    return input(f"\n  ➜  {msg}: ").strip()
