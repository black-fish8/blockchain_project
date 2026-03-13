"""
integrity_checker.py
====================
Command-line interface (CLI) for the File Integrity Checker.

Menu options
------------
  1. Add File to Blockchain      — hash a file and store it in the ledger.
  2. Verify File Integrity       — re-hash and compare against stored record.
  3. View Blockchain             — display all blocks (or filter by file).
  4. Verify Chain Integrity      — detect any tampering in the chain itself.
  5. List Registered Files       — see which files are tracked.
  0. Exit

Run with:
    python integrity_checker.py
"""

import os
import sys
import time

# ── Local modules ──────────────────────────────────────────────────────
from blockchain import Blockchain
from utils import (
    compute_sha256,
    file_info,
    print_banner,
    print_error,
    print_info,
    print_section,
    print_success,
    print_warning,
    prompt,
)


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────

def _resolve_path(raw: str) -> str:
    """
    Accept an absolute path, a relative path, or a path that starts
    with ~ and return an OS-normalised absolute path.
    """
    return os.path.abspath(os.path.expanduser(raw))


def _pause() -> None:
    """Wait for the user to press Enter before redrawing the menu."""
    input("\n  Press Enter to continue…")


# ─────────────────────────────────────────────
#  MENU ACTIONS
# ─────────────────────────────────────────────

def action_add_file(bc: Blockchain) -> None:
    """
    Option 1 — Add a file to the blockchain.

    Steps:
      a) Prompt for the file path.
      b) Compute its SHA-256 hash.
      c) Add a new block to the chain.
      d) Show the resulting block details.
    """
    print_section("ADD FILE TO BLOCKCHAIN")

    raw_path = prompt("Enter the full path to the file")
    if not raw_path:
        print_warning("No path entered — operation cancelled.")
        return

    file_path = _resolve_path(raw_path)

    # ── Validate ──────────────────────────────
    if not os.path.isfile(file_path):
        print_error(f"File not found: {file_path}")
        return

    # ── File metadata ─────────────────────────
    info = file_info(file_path)
    print_info(
        f"File: {info['name']}  |  "
        f"Size: {info['size_human']}  |  "
        f"Modified: {info['modified_at']}"
    )

    # ── Hash ──────────────────────────────────
    print_info("Computing SHA-256 hash…")
    try:
        sha256 = compute_sha256(file_path)
    except (PermissionError, OSError) as exc:
        print_error(f"Cannot read file: {exc}")
        return

    print_info(f"SHA-256: {sha256}")

    # ── Check for existing record ─────────────
    existing = bc.get_last_record(info["name"])
    if existing:
        print_warning(
            f"'{info['name']}' already has a record "
            f"(Block #{existing.index}). A new block will be appended."
        )

    # ── Add block ─────────────────────────────
    block = bc.add_block(file_name=info["name"], file_hash=sha256)

    print_success(
        f"Block #{block.index} added to the blockchain.\n"
        f"  File      : {block.file_name}\n"
        f"  Hash      : {block.file_hash}\n"
        f"  Block Hash: {block.current_hash}\n"
        f"  Timestamp : {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(block.timestamp))}"
    )


# ──────────────────────────────────────────────────────────────────────

def action_verify_file(bc: Blockchain) -> None:
    """
    Option 2 — Verify file integrity.

    Steps:
      a) Prompt for the file path.
      b) Re-compute SHA-256.
      c) Look up the latest stored hash in the blockchain.
      d) Compare and report: authentic or tampered.
    """
    print_section("VERIFY FILE INTEGRITY")

    raw_path = prompt("Enter the full path to the file")
    if not raw_path:
        print_warning("No path entered — operation cancelled.")
        return

    file_path = _resolve_path(raw_path)

    if not os.path.isfile(file_path):
        print_error(f"File not found: {file_path}")
        return

    file_name = os.path.basename(file_path)

    # ── Retrieve stored record ─────────────────
    record = bc.get_last_record(file_name)
    if record is None:
        print_warning(
            f"No blockchain record found for '{file_name}'.\n"
            "   Add the file first (option 1) to start tracking it."
        )
        return

    stored_ts = time.strftime(
        "%Y-%m-%d %H:%M:%S", time.localtime(record.timestamp)
    )
    print_info(
        f"Stored record: Block #{record.index} "
        f"(recorded on {stored_ts})"
    )
    print_info(f"Stored hash : {record.file_hash}")

    # ── Recompute current hash ─────────────────
    print_info("Recomputing current SHA-256 hash…")
    try:
        current_hash = compute_sha256(file_path)
    except (PermissionError, OSError) as exc:
        print_error(f"Cannot read file: {exc}")
        return

    print_info(f"Current hash: {current_hash}")

    # ── Compare ───────────────────────────────
    print()
    if current_hash == record.file_hash:
        print_success(
            "✅  FILE IS AUTHENTIC\n"
            "   The current hash matches the blockchain record.\n"
            "   This file has NOT been modified since it was registered."
        )
    else:
        print_error(
            "🚨  FILE HAS BEEN TAMPERED WITH!\n"
            "   The current hash does NOT match the blockchain record.\n"
            "   This file may have been altered, corrupted, or replaced."
        )

    # ── Show diff summary ──────────────────────
    print()
    print(f"  Stored  : {record.file_hash}")
    print(f"  Current : {current_hash}")
    print(f"  Match   : {'✔  YES' if current_hash == record.file_hash else '✘  NO'}")


# ──────────────────────────────────────────────────────────────────────

def action_view_blockchain(bc: Blockchain) -> None:
    """
    Option 3 — Display all blocks (or filter by file name).
    """
    print_section("VIEW BLOCKCHAIN")

    files = bc.get_all_files()
    if files:
        print_info("Registered files:")
        for i, name in enumerate(files, 1):
            print(f"       {i}. {name}")

    raw = prompt(
        "Enter a file name to filter (or press Enter to show ALL)"
    )
    bc.display(file_filter=raw if raw else None)


# ──────────────────────────────────────────────────────────────────────

def action_verify_chain(bc: Blockchain) -> None:
    """
    Option 4 — Verify the chain hasn't been tampered with at the ledger level.

    This checks every block's internal hash and the chain link between
    consecutive blocks — any tampering will break at least one of these.
    """
    print_section("VERIFY CHAIN INTEGRITY")
    print_info("Scanning all blocks for tampering…")

    is_valid, issues = bc.verify_chain()

    if is_valid:
        print_success(
            f"Blockchain is INTACT. "
            f"All {len(bc.chain)} blocks passed integrity checks."
        )
    else:
        print_error(
            f"Blockchain INTEGRITY VIOLATION DETECTED! "
            f"{len(issues)} issue(s) found:"
        )
        for issue in issues:
            print(f"\n  ⚑  {issue}")


# ──────────────────────────────────────────────────────────────────────

def action_list_files(bc: Blockchain) -> None:
    """
    Option 5 — List all files that have been registered in the blockchain.
    """
    print_section("REGISTERED FILES")

    files = bc.get_all_files()
    if not files:
        print_info("No files have been registered yet.")
        return

    print(f"\n  {'#':<5} {'File Name':<40} {'Latest Block':<15} {'Stored Hash (first 16…)'}")
    print(f"  {'─'*5} {'─'*40} {'─'*15} {'─'*20}")

    for i, name in enumerate(files, 1):
        record = bc.get_last_record(name)
        if record:
            print(
                f"  {i:<5} {name:<40} "
                f"#{record.index:<14} "
                f"{record.file_hash[:16]}…"
            )

    print()


# ─────────────────────────────────────────────
#  MENU LOOP
# ─────────────────────────────────────────────

_MENU = """
  ┌─────────────────────────────────────────┐
  │           MAIN MENU                     │
  ├─────────────────────────────────────────┤
  │  1.  Add File to Blockchain             │
  │  2.  Verify File Integrity              │
  │  3.  View Blockchain                    │
  │  4.  Verify Chain Integrity             │
  │  5.  List Registered Files              │
  │  0.  Exit                               │
  └─────────────────────────────────────────┘"""


def run() -> None:
    """Main entry point — draw the menu and dispatch actions."""
    print_banner()

    # Initialise (or load) the blockchain
    bc = Blockchain()
    print_info(
        f"Blockchain loaded: {len(bc.chain)} block(s) in ledger "
        f"| Storage: {bc.chain_file}"
    )

    dispatch = {
        "1": action_add_file,
        "2": action_verify_file,
        "3": action_view_blockchain,
        "4": action_verify_chain,
        "5": action_list_files,
    }

    while True:
        print(_MENU)
        choice = prompt("Enter your choice").strip()

        if choice == "0":
            print_success("Goodbye! Your blockchain ledger has been saved.")
            sys.exit(0)

        action = dispatch.get(choice)
        if action:
            action(bc)
        else:
            print_warning("Invalid choice — please enter a number from 0–5.")

        _pause()


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == "__main__":
    run()
