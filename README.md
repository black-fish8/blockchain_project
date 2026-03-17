# 🔐 File Integrity Checker — Blockchain Ledger

A Python-based file integrity verification system backed by a **custom blockchain ledger**. Every file you register gets its SHA-256 hash stored in a tamper-evident chain of blocks. Any subsequent modification to the file is instantly detected.

---

## 📁 Project Structure

```
BCproject/
├── blockchain.py          # Block & Blockchain classes (core engine)
├── utils.py               # SHA-256 hashing + console helpers
├── integrity_checker.py   # CLI application (main entry point)
├── app.py                 # Flask web dashboard (optional)
├── templates/
│   └── index.html         # Dark-mode web UI
├── blockchain_data.json   # Auto-generated blockchain ledger (JSON)
└── requirements.txt       # Python dependencies (Flask only)
```

---

## ⚡ Quick Start

### 1 — Install dependencies (for Flask dashboard only)

```bash
pip install -r requirements.txt
```

> The CLI (`integrity_checker.py`) has **no external dependencies** — it runs on the Python standard library alone.

---

### 2 — Run the CLI

```bash
python integrity_checker.py
```

**CLI Menu:**

```
┌─────────────────────────────────────────┐
│           MAIN MENU                     │
├─────────────────────────────────────────┤
│  1.  Add File to Blockchain             │
│  2.  Verify File Integrity              │
│  3.  View Blockchain                    │
│  4.  Verify Chain Integrity             │
│  5.  List Registered Files              │
│  0.  Exit                               │
└─────────────────────────────────────────┘
```

---

### 3 — Run the Flask Web Dashboard (optional)

```bash
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

---

## 🧱 How It Works

### Blockchain Structure

```
Genesis Block (index=0)
  └── Block #1  [file_name | file_hash | timestamp | previous_hash | current_hash]
        └── Block #2  [...]
              └── Block #N  [...]
```

- Each block's **`current_hash`** is a SHA-256 of its own data fields.
- Each block stores the **`previous_hash`** of the block before it.
- Modifying any block breaks the hash chain → instantly detected by `verify_chain()`.

### File Hashing

SHA-256 is computed in 64 KB chunks, so even multi-GB files are handled efficiently without memory issues.

### Tamper Detection — Two Levels

| Level | What is checked |
|---|---|
| **File level** | Re-hash the file and compare against stored hash |
| **Chain level** | Recompute every block hash and verify the `previous_hash` links |

---

## 🌐 API Endpoints (Flask)

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Home dashboard |
| `POST` | `/add` | Upload file → add to blockchain |
| `POST` | `/verify` | Upload file → verify integrity |
| `GET` | `/chain` | View full blockchain (HTML table) |
| `GET` | `/api/chain` | Full chain as JSON |
| `GET` | `/api/chain/verify` | Chain integrity check as JSON |

---

## 🛠️ Module Reference

### `blockchain.py`
| Class | Key Method | Description |
|---|---|---|
| `Block` | `_compute_hash()` | SHA-256 of block's own data |
| `Block` | `to_dict()` / `from_dict()` | JSON serialisation |
| `Blockchain` | `add_block(name, hash)` | Append a new record |
| `Blockchain` | `get_last_record(name)` | Last block for a file |
| `Blockchain` | `verify_chain()` | Scan for tampering |
| `Blockchain` | `display()` | Pretty-print to terminal |

### `utils.py`
| Function | Description |
|---|---|
| `compute_sha256(path)` | Chunked SHA-256 hash of any file |
| `file_info(path)` | Name, size, last-modified metadata |
| `print_success/error/warning/info` | Coloured console output |

---

## 📖 Real-World Example: Secure Document Verification 📄

Universities or companies can store certificate hashes on this blockchain to guarantee authenticity.

### Scenario: Verifying a Student's Degree
1. **Issuing the Degree:**
   - A university generates a digital degree for a student ("Mayank").
   - The admin uploads `Mayank_Degree_2026.pdf` to this **File Integrity Checker**.
   - The system automatically computes the SHA-256 hash (e.g., `A98B76...`) and locks it into the blockchain.
   - The university sends the PDF to Mayank.

2. **The Verification Process:**
   - Mayank applies for a job and submits his PDF degree to the employer.
   - The employer wants to ensure Mayank didn't fraudulently alter his grades.
   - The employer takes the PDF and uploads it to the `/verify` portal of this application.
   - The system re-calculates the hash.
   - **Result:** If Mayank changed *even one pixel* in that PDF, the new hash will be completely different. The system will immediately flag it with a **"🚨 FILE HAS BEEN TAMPERED WITH!"** alert because the new hash won't match the `A98B76...` locked in the blockchain.

**Perfect for verifying:**
- 🎓 **University Degrees & Certificates**
- 🤝 **Legal Contracts & Agreements**
- 🏠 **Real Estate Property Documents**
- ⚖️ **Digital Evidence & Forensics**

---

## 📖 Basic Workflow
# 1. Register a file
> python integrity_checker.py
  Choose: 1
  Path: C:\Users\Me\Documents\contract.pdf
  ✔ Block #1 added — SHA-256: a3f1c9...

# 2. Verify immediately → should be authentic
  Choose: 2
  Path: C:\Users\Me\Documents\contract.pdf
  ✅ FILE IS AUTHENTIC

# 3. Modify the file externally, then verify again
  Choose: 2
  Path: C:\Users\Me\Documents\contract.pdf
  🚨 FILE HAS BEEN TAMPERED WITH!
```

---

## 🔒 Security Notes

- SHA-256 is a cryptographic hash — two different files will produce different hashes with overwhelming probability.
- The blockchain ledger (`blockchain_data.json`) is stored locally. In production you would typically protect this file with OS-level permissions or store it on an external server.
- This project is designed for **educational and local integrity verification** purposes.

---

*Built with Python 3.10+ · hashlib · Flask · Zero external blockchain dependencies*
