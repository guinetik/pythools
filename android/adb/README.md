# adb pull, but resilient 🤖📥

A recursive Android → PC file puller for the worst case. Born from an actual
Galaxy Z Fold3 recovery: dead inner touchscreen, PIN entered by other means,
then ~39 GB of photos and videos dragged off over a **USB link that kept
dropping mid-transfer**. Plain `adb pull` gave up a dozen times and lost
gigabytes each time. This tool doesn't.

## Why not just `adb pull /sdcard ./backup`?

Because on a flaky link that one command will:

- **die partway and restart from zero** — no resume, so every drop is expensive
- **hang forever** on a single wedged file, freezing the whole transfer
- **choke on filenames** with accents/spaces when `adb.exe` gets them via the
  Windows command line
- **silently "lose"** files whose names end in a dot (Windows strips it)
- give you **no proof** the copy is actually complete

## What this does instead

| Problem | Fix |
|---|---|
| Link drops mid-transfer | **Self-heals** — auto `adb reconnect` → `kill-server`/`start-server`, then continues |
| Re-copying gigabytes after a drop | **Resumable** — skips any file already on disk with a matching size |
| One file hangs the whole run | **Per-file timeout** scaled to size; a hung pull is killed and retried |
| Accented / spaced names | Pulled directly (Python passes UTF-8 argv cleanly); if that ever fails, an **on-device ASCII-staging fallback** copies them under safe names + a manifest so the bad names never cross the Windows command line |
| Windows drops trailing dots (`DOC-….` → `DOC-…`) | Recognized during skip **and** verify, so they don't read as missing |
| "Is it actually complete?" | **Verify pass** compares every file's size on phone vs PC and reports misses |

## Requirements

- Python 3.7+
- `adb` in PATH, with **USB debugging authorized** on the device
  (unlock the phone → accept the "Allow USB debugging" prompt)

No pip dependencies — standard library only.

## Usage

```bash
# Pull specific folders and verify every file at the end
python pull.py /sdcard/DCIM /sdcard/Pictures --dest ./backup

# Everything on internal storage
python pull.py /sdcard --dest ./backup

# See what would be pulled, copy nothing
python pull.py /sdcard/DCIM --dest ./backup --dry-run

# Just re-check an existing backup against the phone
python pull.py /sdcard/DCIM --dest ./backup --verify-only

# Multiple devices: pick one by serial (from `adb devices`)
python pull.py /sdcard/DCIM --dest ./backup --serial RQCT102JLBJ
```

### ⚠️ Windows shells and `/sdcard` paths

**Git Bash / MSYS rewrites `/sdcard/...` into a Windows path** (e.g.
`C:/Program Files/Git/sdcard/...`) *before Python sees it*, so the tool gets a
bogus remote path and finds 0 files. Run it from **PowerShell or cmd**, or
prefix the command with `MSYS_NO_PATHCONV=1`. From PowerShell it Just Works.

## Options

| Flag | Meaning |
|---|---|
| `--dest DIR` | Local destination (required) |
| `--serial S` | Target a specific device serial |
| `--max-attempts N` | Retry attempts per file (default 5) |
| `--dry-run` | Inventory + report, no copying |
| `--verify-only` | Verify local copies against the device, no copying |

## Exit codes

- `0` — every file verified present with matching size
- `1` — finished, but some files still missing
- `2` — no authorized device found

## Tests

```bash
python -m pytest test_pull.py -q
```

Covers the parts where the real bugs lived: CRLF-tainted inventory parsing,
`/sdcard`→local path mapping, per-size timeout scaling, Windows trailing-dot
normalization, resumable skip-by-size, and the retry/self-heal loop (via a
deterministic fake adb client — no phone needed).
