#!/usr/bin/env python3
"""
adb pull, but resilient.

A recursive Android -> PC file puller built for the worst case: a phone with a
dead touchscreen, an unstable USB link that drops mid-transfer, filenames with
accents that ``adb.exe`` mangles on the Windows command line, and WhatsApp
documents whose names end in a dot that Windows silently strips. It is
resumable (skips files already copied with a matching size), self-healing
(reconnects and restarts the adb server when the device vanishes), and it
verifies every file by size at the end.

Born from an actual Galaxy Z Fold3 recovery. Every gotcha here is one that bit.

Usage:
    python pull.py /sdcard/DCIM /sdcard/Pictures --dest ./backup --verify
    python pull.py /sdcard/DCIM --dest ./backup --dry-run
    python pull.py /sdcard --dest ./backup            # whole internal storage

Requires: adb in PATH, USB debugging authorized on the device.
"""
from __future__ import annotations

import argparse
import logging
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Sequence

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("adb-pull")

# Per-file pull timeout: a floor so tiny files still tolerate a slow link,
# growing with size, capped so one giant video can't stall forever.
TIMEOUT_BASE = 45          # seconds
TIMEOUT_PER_BYTE = 1 / (3 * 1024 * 1024)   # +1s per 3 MB
TIMEOUT_CAP = 300          # seconds
DEVICE_ROOT = "/sdcard/"


# --------------------------------------------------------------------------- #
# Pure helpers (unit tested)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class DeviceFile:
    """One file on the device: its absolute path and byte size."""
    path: str
    size: int


def parse_inventory(text: str) -> List[DeviceFile]:
    """Parse ``size<TAB>path`` lines from ``adb shell find -printf``.

    Tolerates CRLF line endings (adb on Windows) and blank lines. Paths may
    contain spaces, so we split on the first tab only.
    """
    files: List[DeviceFile] = []
    for raw in text.splitlines():
        line = raw.rstrip("\r")
        if not line.strip():
            continue
        size_str, sep, path = line.partition("\t")
        if not sep or not path:
            continue
        try:
            files.append(DeviceFile(path, int(size_str)))
        except ValueError:
            continue
    return files


def device_to_local(remote_path: str, dest: Path, device_root: str = DEVICE_ROOT) -> Path:
    """Map ``/sdcard/DCIM/a.jpg`` -> ``dest/DCIM/a.jpg``."""
    rel = remote_path
    if rel.startswith(device_root):
        rel = rel[len(device_root):]
    rel = rel.lstrip("/")
    target = dest
    for part in rel.split("/"):
        target = target / part
    return target


def timeout_for_size(size: int) -> int:
    """Seconds to allow one pull, scaled by size and clamped to [base, cap]."""
    return int(min(TIMEOUT_CAP, max(TIMEOUT_BASE, TIMEOUT_BASE + size * TIMEOUT_PER_BYTE)))


def windows_normalize(name: str) -> str:
    """How Windows stores a name: trailing dots and spaces are stripped.

    ``'DOC-20250101-WA0001.'`` -> ``'DOC-20250101-WA0001'``.
    Preserves the special entries ``.`` and ``..``.
    """
    if name in (".", ".."):
        return name
    return name.rstrip(". ")


def local_candidates(remote_path: str, dest: Path, device_root: str = DEVICE_ROOT) -> List[Path]:
    """Local paths a device file may occupy: the exact mapping, plus the
    Windows-normalized mapping (trailing dot/space stripped per component)."""
    exact = device_to_local(remote_path, dest, device_root)
    rel = remote_path
    if rel.startswith(device_root):
        rel = rel[len(device_root):]
    rel = rel.lstrip("/")
    normalized = dest
    for part in rel.split("/"):
        normalized = normalized / windows_normalize(part)
    candidates = [exact]
    if normalized != exact:
        candidates.append(normalized)
    return candidates


def _size_on_disk(path: Path) -> Optional[int]:
    try:
        return path.stat().st_size
    except OSError:
        return None


def needs_pull(df: DeviceFile, candidates: Sequence[Path],
               size_of: Callable[[Path], Optional[int]] = _size_on_disk) -> bool:
    """True unless some candidate path already holds the file at the right size."""
    for cand in candidates:
        if size_of(cand) == df.size:
            return False
    return True


# --------------------------------------------------------------------------- #
# adb boundary
# --------------------------------------------------------------------------- #
class AdbClient:
    """Thin wrapper over the ``adb`` binary for one device serial."""

    def __init__(self, serial: Optional[str] = None):
        self.serial = serial

    def _base(self) -> List[str]:
        return ["adb"] + (["-s", self.serial] if self.serial else [])

    def _run(self, args: List[str], timeout: Optional[int] = None) -> subprocess.CompletedProcess:
        return subprocess.run(self._base() + args, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout)

    def is_online(self) -> bool:
        try:
            out = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=15).stdout
        except (subprocess.SubprocessError, OSError):
            return False
        for line in out.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2 and parts[1] == "device":
                if self.serial is None or parts[0] == self.serial:
                    return True
        return False

    def reconnect(self) -> None:
        try:
            self._run(["reconnect"], timeout=20)
        except subprocess.SubprocessError:
            pass

    def restart(self) -> None:
        try:
            subprocess.run(["adb", "kill-server"], capture_output=True, timeout=20)
            subprocess.run(["adb", "start-server"], capture_output=True, timeout=20)
        except (subprocess.SubprocessError, OSError):
            pass

    def list_files(self, remote_dirs: Sequence[str]) -> str:
        quoted = " ".join(f"'{d}'" for d in remote_dirs)
        cmd = f"find {quoted} -type f -printf '%s\\t%p\\n' 2>/dev/null"
        return self._run(["shell", cmd], timeout=300).stdout

    def pull(self, remote: str, local_path: Path, timeout: int) -> bool:
        """Pull one file. Returns True on a clean exit (not a hang)."""
        local_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self._run(["pull", "-a", remote, str(local_path)], timeout=timeout)
            return True
        except subprocess.TimeoutExpired:
            return False

    def shell(self, cmd: str, timeout: int = 300) -> str:
        return self._run(["shell", cmd], timeout=timeout).stdout

    def push(self, local: Path, remote: str) -> None:
        self._run(["push", str(local), remote], timeout=120)


# --------------------------------------------------------------------------- #
# Orchestrator (retry loop unit tested via a fake client)
# --------------------------------------------------------------------------- #
@dataclass
class Summary:
    total: int = 0
    pulled: int = 0
    skipped: int = 0
    failed: int = 0
    recovered_staged: int = 0
    verified_ok: int = 0
    missing: int = 0


class Puller:
    """Drives an :class:`AdbClient` (or any duck-typed stand-in) to copy files
    resiliently: skip-if-present, per-file timeout, retry, and self-heal."""

    def __init__(self, client, dest: Path, device_root: str = DEVICE_ROOT,
                 max_attempts: int = 5, dry_run: bool = False):
        self.client = client
        self.dest = Path(dest)
        self.device_root = device_root
        self.max_attempts = max_attempts
        self.dry_run = dry_run

    def _ensure_online(self) -> bool:
        if self.client.is_online():
            return True
        self.client.reconnect()
        if self.client.is_online():
            return True
        self.client.restart()
        return self.client.is_online()

    def pull_file(self, df: DeviceFile) -> bool:
        candidates = local_candidates(df.path, self.dest, self.device_root)
        if not needs_pull(df, candidates):
            return True  # already have it (resumable) - no pull attempted
        target = candidates[0]
        if self.dry_run:
            return True
        timeout = timeout_for_size(df.size)
        for _ in range(self.max_attempts):
            if not self.client.is_online():
                self._ensure_online()
            clean = self.client.pull(df.path, target, timeout)
            if _size_on_disk(target) == df.size:
                return True
            if not clean:
                # a hang/drop wedged the link; reset before the next attempt
                self._ensure_online()
        return False

    def run(self, remote_dirs: Sequence[str]) -> Summary:
        summary = Summary()
        text = self.client.list_files(remote_dirs)
        files = parse_inventory(text)
        summary.total = len(files)
        logger.info("Inventory: %d files across %s", summary.total, ", ".join(remote_dirs))

        fails: List[DeviceFile] = []
        for i, df in enumerate(files, 1):
            candidates = local_candidates(df.path, self.dest, self.device_root)
            if not needs_pull(df, candidates):
                summary.skipped += 1
            elif self.pull_file(df):
                summary.pulled += 1
            else:
                summary.failed += 1
                fails.append(df)
            if i % 200 == 0:
                logger.info("[%d/%d] pulled=%d skipped=%d failed=%d",
                            i, summary.total, summary.pulled, summary.skipped, summary.failed)

        if fails and not self.dry_run:
            recovered = self._recover_via_staging(fails)
            summary.recovered_staged = recovered
            summary.failed -= recovered

        self._verify(files, summary)
        return summary

    def _recover_via_staging(self, fails: Sequence[DeviceFile]) -> int:
        """Last resort for names adb.exe mangles on the Windows command line
        (accents/spaces): copy each file on-device to an ASCII-named staging
        dir with a manifest, pull the staging dir, then place them locally.
        The problematic names never cross the Windows argv boundary."""
        if not hasattr(self.client, "shell"):
            return 0
        logger.info("Recovering %d file(s) via on-device staging...", len(fails))
        list_body = "\n".join(df.path for df in fails) + "\n"
        list_local = self.dest / "_pull_list.txt"
        list_local.write_text(list_body, encoding="utf-8")
        try:
            self.client.push(list_local, "/sdcard/_pull_list.txt")
            stage_script = (
                'rm -rf /sdcard/_pull_stage; mkdir -p /sdcard/_pull_stage; i=0; '
                'while IFS= read -r p; do [ -z "$p" ] && continue; i=$((i+1)); '
                'n=$(printf "%04d" "$i"); '
                'if cp "$p" "/sdcard/_pull_stage/$n" 2>/dev/null; then '
                'printf "%s\\t%s\\n" "$n" "$p"; fi; '
                'done < /sdcard/_pull_list.txt > /sdcard/_pull_stage/_manifest.tsv; '
                'cat /sdcard/_pull_stage/_manifest.tsv'
            )
            manifest = self.client.shell(stage_script)
            stage_local = self.dest / "_stage"
            self.client.pull("/sdcard/_pull_stage", stage_local, timeout_for_size(0))
            recovered = 0
            for line in manifest.splitlines():
                line = line.rstrip("\r")
                num, sep, dpath = line.partition("\t")
                if not sep:
                    continue
                staged = self._find_staged(stage_local, num)
                if staged is None:
                    continue
                target = device_to_local(dpath, self.dest, self.device_root)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(staged.read_bytes())
                recovered += 1
            self.client.shell("rm -rf /sdcard/_pull_stage /sdcard/_pull_list.txt")
            logger.info("Staging recovered %d/%d file(s).", recovered, len(fails))
            return recovered
        finally:
            try:
                list_local.unlink()
            except OSError:
                pass

    @staticmethod
    def _find_staged(stage_local: Path, num: str) -> Optional[Path]:
        for p in stage_local.rglob(num):
            if p.is_file() and p.name == num:
                return p
        return None

    def _verify(self, files: Sequence[DeviceFile], summary: Summary) -> None:
        for df in files:
            candidates = local_candidates(df.path, self.dest, self.device_root)
            if needs_pull(df, candidates):
                summary.missing += 1
            else:
                summary.verified_ok += 1


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Resilient recursive adb file puller (resumable, self-healing, verified).")
    parser.add_argument("remote_dirs", nargs="+",
                        help="Device directories to pull, e.g. /sdcard/DCIM /sdcard/Pictures")
    parser.add_argument("--dest", required=True, type=Path, help="Local destination folder")
    parser.add_argument("--serial", help="adb device serial (for multiple devices)")
    parser.add_argument("--max-attempts", type=int, default=5,
                        help="Retry attempts per file (default: 5)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Inventory and report what would be pulled, without copying")
    parser.add_argument("--verify-only", action="store_true",
                        help="Skip pulling; just verify local copies against the device")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    args.dest.mkdir(parents=True, exist_ok=True)
    client = AdbClient(args.serial)
    if not client.is_online():
        logger.info("Device not online; attempting to connect...")
        client.reconnect()
        if not client.is_online():
            client.restart()
    if not client.is_online():
        logger.error("No authorized device. Check the cable and 'Allow USB debugging' on the phone.")
        return 2

    puller = Puller(client, args.dest, max_attempts=args.max_attempts,
                    dry_run=args.dry_run or args.verify_only)
    summary = puller.run(args.remote_dirs)

    logger.info("=" * 60)
    logger.info("total=%d pulled=%d skipped=%d recovered_staged=%d failed=%d",
                summary.total, summary.pulled, summary.skipped,
                summary.recovered_staged, summary.failed)
    logger.info("VERIFY: ok=%d missing=%d", summary.verified_ok, summary.missing)
    if summary.missing == 0:
        logger.info(">>> COMPLETE: every file verified present with matching size.")
        return 0
    logger.warning(">>> %d file(s) still missing.", summary.missing)
    return 1


if __name__ == "__main__":
    sys.exit(main())
