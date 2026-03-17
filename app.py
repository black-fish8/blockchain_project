"""
app.py
======
Optional Flask web dashboard for the File Integrity Checker.

Endpoints
---------
  GET  /                  — Welcome / landing page
  GET  /dashboard         — Main application dashboard
  POST /add               — Add a file to the blockchain (file upload)
  POST /verify            — Verify an uploaded file's integrity
  GET  /chain             — View the full blockchain (JSON or HTML)
  GET  /api/chain         — Return the full chain as JSON (REST)
  GET  /api/chain/verify  — Chain integrity check as JSON

Run with:
    python app.py
Then open: http://127.0.0.1:5000
"""

import os
import tempfile
import time

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

# ── Local modules ──────────────────────────────────────────────────────
from blockchain import Blockchain
from utils import compute_sha256, file_info

# ─────────────────────────────────────────────
#  APP SETUP
# ─────────────────────────────────────────────

app = Flask(__name__)
app.secret_key = os.urandom(24)   # for flash messages

# One shared blockchain instance for the whole Flask app
bc = Blockchain()

# Temporary folder for uploads (files are hashed then immediately deleted)
UPLOAD_FOLDER = tempfile.mkdtemp(prefix="fic_")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Maximum upload size: 500 MB
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────

def _fmt_ts(unix_ts: float) -> str:
    """Format a Unix timestamp as a readable string."""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(unix_ts))


def _chain_as_dicts() -> list[dict]:
    """Return all blocks as dicts enriched with a human-readable timestamp."""
    result = []
    for block in bc.chain:
        d = block.to_dict()
        d["timestamp_human"] = _fmt_ts(d["timestamp"])
        result.append(d)
    return result


# ─────────────────────────────────────────────
#  ROUTES — HTML
# ─────────────────────────────────────────────

@app.route("/")
def welcome():
    """Welcome / landing page — shown when the app first loads."""
    return render_template("welcome.html")


# ──────────────────────────────────────────────

@app.route("/dashboard")
def dashboard():
    """Main dashboard — shows summary stats and registered files."""
    is_valid, issues = bc.verify_chain()
    files = bc.get_all_files()
    stats = {
        "total_blocks"  : len(bc.chain),
        "total_files"   : len(files),
        "chain_valid"   : is_valid,
        "chain_issues"  : issues,
    }
    return render_template("index.html", stats=stats, files=files)


# ──────────────────────────────────────────────

@app.route("/add", methods=["POST"])
def add_file():
    """
    Handle file upload → compute SHA-256 → add block → redirect home.
    The uploaded file is stored temporarily, hashed, then deleted.
    """
    if "file" not in request.files:
        flash("No file part in the request.", "error")
        return redirect(url_for("dashboard"))

    uploaded = request.files["file"]
    if uploaded.filename == "":
        flash("No file selected.", "error")
        return redirect(url_for("dashboard"))

    # Save to temp location
    safe_name = os.path.basename(uploaded.filename)
    tmp_path  = os.path.join(app.config["UPLOAD_FOLDER"], safe_name)
    uploaded.save(tmp_path)

    try:
        info     = file_info(tmp_path)
        sha256   = compute_sha256(tmp_path)
        block    = bc.add_block(file_name=safe_name, file_hash=sha256)
        flash(
            f"✔ '{safe_name}' added as Block #{block.index}. "
            f"SHA-256: {sha256[:16]}…",
            "success",
        )
    except Exception as exc:
        flash(f"Error adding file: {exc}", "error")
    finally:
        # Always remove the temp file — we only needed the hash
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    return redirect(url_for("dashboard"))


# ──────────────────────────────────────────────

@app.route("/verify", methods=["POST"])
def verify_file():
    """
    Handle file upload → re-hash → compare against blockchain record.
    Returns result to a dedicated result page.
    """
    if "file" not in request.files:
        flash("No file part in the request.", "error")
        return redirect(url_for("index"))

    uploaded = request.files["file"]
    if uploaded.filename == "":
        flash("No file selected.", "error")
        return redirect(url_for("index"))

    safe_name = os.path.basename(uploaded.filename)
    tmp_path  = os.path.join(app.config["UPLOAD_FOLDER"], safe_name)
    uploaded.save(tmp_path)

    try:
        current_hash = compute_sha256(tmp_path)
        record       = bc.get_last_record(safe_name)

        if record is None:
            result = {
                "status"   : "unknown",
                "message"  : f"No blockchain record found for '{safe_name}'.",
                "file_name": safe_name,
            }
        elif current_hash == record.file_hash:
            result = {
                "status"       : "authentic",
                "message"      : "File is AUTHENTIC — hash matches blockchain record.",
                "file_name"    : safe_name,
                "current_hash" : current_hash,
                "stored_hash"  : record.file_hash,
                "block_index"  : record.index,
                "recorded_at"  : _fmt_ts(record.timestamp),
            }
        else:
            result = {
                "status"       : "tampered",
                "message"      : "File has been TAMPERED WITH — hash mismatch!",
                "file_name"    : safe_name,
                "current_hash" : current_hash,
                "stored_hash"  : record.file_hash,
                "block_index"  : record.index,
                "recorded_at"  : _fmt_ts(record.timestamp),
            }
    except Exception as exc:
        result = {
            "status" : "error",
            "message": str(exc),
        }
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    return render_template("index.html",
                           stats=_build_stats(),
                           files=bc.get_all_files(),
                           verify_result=result,
                           dashboard=True)


# ──────────────────────────────────────────────

@app.route("/chain")
def view_chain():
    """View the entire blockchain in a readable HTML table."""
    blocks    = _chain_as_dicts()
    is_valid, issues = bc.verify_chain()
    return render_template("index.html",
                           stats=_build_stats(),
                           files=bc.get_all_files(),
                           chain_blocks=blocks,
                           chain_valid=is_valid,
                           chain_issues=issues)


# ─────────────────────────────────────────────
#  ROUTES — REST / JSON
# ─────────────────────────────────────────────

@app.route("/api/chain")
def api_chain():
    """Return the full blockchain as JSON."""
    is_valid, issues = bc.verify_chain()
    return jsonify({
        "chain_valid": is_valid,
        "issues"     : issues,
        "blocks"     : _chain_as_dicts(),
    })


@app.route("/api/chain/verify")
def api_verify_chain():
    """Verify the chain integrity and return JSON."""
    is_valid, issues = bc.verify_chain()
    return jsonify({"chain_valid": is_valid, "issues": issues})


# ─────────────────────────────────────────────
#  INTERNAL HELPERS
# ─────────────────────────────────────────────

def _build_stats() -> dict:
    is_valid, issues = bc.verify_chain()
    return {
        "total_blocks": len(bc.chain),
        "total_files" : len(bc.get_all_files()),
        "chain_valid" : is_valid,
        "chain_issues": issues,
    }


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("\n  File Integrity Checker — Blockchain Ledger")
    print("  Welcome Page : http://127.0.0.1:5000")
    print("  Dashboard    : http://127.0.0.1:5000/dashboard\n")
    app.run(debug=True, port=5000)
