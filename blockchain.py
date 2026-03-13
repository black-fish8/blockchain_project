"""
blockchain.py
=============
Core blockchain module for the File Integrity Checker.

This module defines:
  - Block       : A single block in the blockchain.
  - Blockchain  : The full chain of blocks with integrity verification.

Each block records a file's name, SHA-256 hash, and timestamp, and is
linked to the previous block via its hash — making any tampering
immediately detectable through chain verification.
"""

import hashlib
import json
import os
import time


# ─────────────────────────────────────────────
#  BLOCK
# ─────────────────────────────────────────────

class Block:
    """
    Represents a single block in the blockchain.

    Attributes
    ----------
    index         : int   – Position of this block in the chain (0 = genesis).
    timestamp     : float – Unix timestamp of when the block was created.
    file_name     : str   – Name of the file being recorded.
    file_hash     : str   – SHA-256 hash of the file's contents.
    previous_hash : str   – Hash of the preceding block (links the chain).
    current_hash  : str   – SHA-256 hash of this block's own data.
    """

    def __init__(self, index: int, timestamp: float,
                 file_name: str, file_hash: str, previous_hash: str):
        self.index         = index
        self.timestamp     = timestamp
        self.file_name     = file_name
        self.file_hash     = file_hash
        self.previous_hash = previous_hash
        # Compute and store this block's own hash
        self.current_hash  = self._compute_hash()

    # ------------------------------------------------------------------
    def _compute_hash(self) -> str:
        """
        Compute the SHA-256 hash that represents *this* block.

        The hash is derived from a JSON dump of the block's core fields
        (index, timestamp, file_name, file_hash, previous_hash) so that
        any change to any of these fields will produce a completely
        different hash — making tampering obvious.
        """
        block_data = {
            "index"        : self.index,
            "timestamp"    : self.timestamp,
            "file_name"    : self.file_name,
            "file_hash"    : self.file_hash,
            "previous_hash": self.previous_hash,
        }
        block_string = json.dumps(block_data, sort_keys=True)
        return hashlib.sha256(block_string.encode()).hexdigest()

    # ------------------------------------------------------------------
    def to_dict(self) -> dict:
        """Return a plain-dict representation (used for JSON storage)."""
        return {
            "index"        : self.index,
            "timestamp"    : self.timestamp,
            "file_name"    : self.file_name,
            "file_hash"    : self.file_hash,
            "previous_hash": self.previous_hash,
            "current_hash" : self.current_hash,
        }

    # ------------------------------------------------------------------
    @classmethod
    def from_dict(cls, data: dict) -> "Block":
        """Reconstruct a Block from a plain dict (loaded from JSON storage)."""
        block = cls(
            index         = data["index"],
            timestamp     = data["timestamp"],
            file_name     = data["file_name"],
            file_hash     = data["file_hash"],
            previous_hash = data["previous_hash"],
        )
        # Ensure stored hash matches what we recompute — catches file corruption
        if block.current_hash != data["current_hash"]:
            raise ValueError(
                f"Block {data['index']} is corrupted: "
                f"stored hash does not match recomputed hash."
            )
        return block

    # ------------------------------------------------------------------
    def __repr__(self) -> str:
        ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.timestamp))
        return (
            f"Block(index={self.index}, "
            f"file='{self.file_name}', "
            f"time='{ts}')"
        )


# ─────────────────────────────────────────────
#  BLOCKCHAIN
# ─────────────────────────────────────────────

# Default path where the chain is persisted as JSON
DEFAULT_CHAIN_FILE = os.path.join(os.path.dirname(__file__), "blockchain_data.json")


class Blockchain:
    """
    A simple append-only blockchain that records file hashes.

    The chain is automatically loaded from disk on construction and
    saved back after every mutation (add_block).

    Public Methods
    --------------
    add_block(file_name, file_hash)  – Append a new record.
    get_last_record(file_name)       – Retrieve the latest block for a file.
    verify_chain()                   – Check the entire chain for tampering.
    display()                        – Pretty-print all blocks to stdout.
    """

    def __init__(self, chain_file: str = DEFAULT_CHAIN_FILE):
        self.chain_file = chain_file
        self.chain: list[Block] = []
        self._load()

        # If no data exists yet, create the genesis block
        if not self.chain:
            self._create_genesis_block()

    # ------------------------------------------------------------------
    #  Genesis
    # ------------------------------------------------------------------

    def _create_genesis_block(self) -> None:
        """
        The genesis block is block #0 — the anchor of the entire chain.
        It has no real file data; its purpose is to give block #1 a valid
        'previous_hash' to reference.
        """
        genesis = Block(
            index         = 0,
            timestamp     = time.time(),
            file_name     = "GENESIS",
            file_hash     = "0" * 64,   # placeholder: 64 zeros
            previous_hash = "0" * 64,   # no predecessor
        )
        self.chain.append(genesis)
        self._save()

    # ------------------------------------------------------------------
    #  Public API
    # ------------------------------------------------------------------

    def add_block(self, file_name: str, file_hash: str) -> Block:
        """
        Create a new block for *file_name* with *file_hash* and append
        it to the chain.

        Returns the newly created Block.
        """
        last_block = self.chain[-1]
        new_block  = Block(
            index         = last_block.index + 1,
            timestamp     = time.time(),
            file_name     = file_name,
            file_hash     = file_hash,
            previous_hash = last_block.current_hash,
        )
        self.chain.append(new_block)
        self._save()
        return new_block

    # ------------------------------------------------------------------

    def get_last_record(self, file_name: str) -> Block | None:
        """
        Return the most recent block recorded for *file_name*, or
        None if the file has never been added.
        """
        # Traverse the chain in reverse so we find the latest entry first
        for block in reversed(self.chain):
            if block.file_name == file_name:
                return block
        return None

    # ------------------------------------------------------------------

    def verify_chain(self) -> tuple[bool, list[str]]:
        """
        Verify the integrity of the entire blockchain.

        Checks two things for every block after the genesis:
          1. current_hash matches a fresh recomputation of the block data.
          2. previous_hash matches the current_hash of the preceding block.

        Returns
        -------
        (is_valid, issues)
          is_valid : bool        – True if chain is intact, False otherwise.
          issues   : list[str]   – Human-readable descriptions of any problems.
        """
        issues: list[str] = []

        for i in range(1, len(self.chain)):
            curr  = self.chain[i]
            prev  = self.chain[i - 1]

            # ── Check 1: block's own hash is still valid ──
            recomputed = curr._compute_hash()
            if curr.current_hash != recomputed:
                issues.append(
                    f"Block #{curr.index} ('{curr.file_name}'): "
                    f"data hash mismatch — block may have been tampered with."
                )

            # ── Check 2: previous_hash pointer is correct ──
            if curr.previous_hash != prev.current_hash:
                issues.append(
                    f"Block #{curr.index} ('{curr.file_name}'): "
                    f"broken chain link — previous_hash does not match "
                    f"Block #{prev.index}'s hash."
                )

        is_valid = len(issues) == 0
        return is_valid, issues

    # ------------------------------------------------------------------

    def get_all_files(self) -> list[str]:
        """Return a sorted list of unique file names recorded in the chain."""
        names = {b.file_name for b in self.chain if b.file_name != "GENESIS"}
        return sorted(names)

    # ------------------------------------------------------------------

    def display(self, file_filter: str | None = None) -> None:
        """
        Pretty-print every block in the chain to stdout.

        Parameters
        ----------
        file_filter : str | None
            If given, only show blocks for that specific file.
        """
        print("\n" + "═" * 70)
        print("  BLOCKCHAIN LEDGER")
        print("═" * 70)

        shown = 0
        for block in self.chain:
            if file_filter and block.file_name != file_filter and block.file_name != "GENESIS":
                continue

            ts = time.strftime(
                "%Y-%m-%d %H:%M:%S", time.localtime(block.timestamp)
            )
            print(f"\n  ┌─ Block #{block.index}")
            print(f"  │  File Name     : {block.file_name}")
            print(f"  │  Timestamp     : {ts}")
            print(f"  │  File Hash     : {block.file_hash}")
            print(f"  │  Previous Hash : {block.previous_hash}")
            print(f"  └─ Current Hash  : {block.current_hash}")
            shown += 1

        if shown == 0:
            print("\n  (no matching records found)")
        print("\n" + "═" * 70 + "\n")

    # ------------------------------------------------------------------
    #  Persistence (JSON)
    # ------------------------------------------------------------------

    def _save(self) -> None:
        """Persist the entire chain to *chain_file* as JSON."""
        data = [block.to_dict() for block in self.chain]
        with open(self.chain_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def _load(self) -> None:
        """Load the chain from *chain_file* if it exists."""
        if not os.path.exists(self.chain_file):
            return  # fresh start; genesis will be created by __init__

        with open(self.chain_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.chain = []
        for item in data:
            try:
                self.chain.append(Block.from_dict(item))
            except ValueError as e:
                # Surface corruption immediately rather than silently ignoring
                print(f"[WARN] {e}")
