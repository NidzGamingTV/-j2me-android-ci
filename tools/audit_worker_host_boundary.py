#!/usr/bin/env python3
"""Read-only inventory of parent-Activity/J2ME host coupling in the pinned engine.

This is a line-oriented source audit, not a Java parser or proof of safety.
It records the exact remaining host/runtime boundaries so they can be burned
down deliberately before a worker-mode Activity integration is enabled.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

PINNED_REVISION = "4c6da8438d9226973820b3de902f35efc225d952"
JAVA_ROOT = Path("app/src/main/java")

PATTERNS: dict[str, tuple[str, str]] = {
    "micro_activity_type_reference": (
        r"\bMicroActivity\b",
        "Any typed reference to the manifest-declared parent Activity.",
    ),
    "context_holder_activity_lookup": (
        r"\bContextHolder\s*\.\s*getActivity\s*\(",
        "Runtime code reaching through the process-global Activity holder.",
    ),
    "typed_displayable_host_bridge": (
        r"\b(?:setCurrent|current)\s*\(\s*Displayable\b|\bDisplayable\s+getCurrent\s*\(",
        "Parent Activity method/API exposing child-loaded Displayable types.",
    ),
    "midlet_thread_static_lifecycle_call": (
        r"\bMidletThread\s*\.\s*(?:create|notifyDestroyed|notifyPaused|pauseApp|resumeApp|destroyApp)\s*\(",
        "Direct calls into a class whose lifecycle state is currently static.",
    ),
    "process_kill": (
        r"\bProcess\s*\.\s*killProcess\s*\(",
        "Process termination that cannot be used for one-worker teardown.",
    ),
    "global_java_property_write": (
        r"\bSystem\s*\.\s*setProperty\s*\(",
        "Process-global Java system-property mutation.",
    ),
    "context_holder_mutable_static": (
        r"\bstatic\s+(?:final\s+)?(?:WeakReference<MicroActivity>|MicroActivity|VirtualKeyboard|Display|VibrationController|ArrayList<ActivityResultListener>)\b",
        "Mutable ContextHolder state that needs an explicit worker/host ownership decision.",
    ),
    "record_store_static_manager": (
        r"\bstatic\s+final\s+AndroidRecordStoreManager\s+recordStoreManager\b",
        "Static RMS manager; its backing storage root must be confirmed worker-local.",
    ),
}

REQUIRED_FILES = (
    "javax/microedition/shell/MicroActivity.java",
    "javax/microedition/shell/MidletThread.java",
    "javax/microedition/util/ContextHolder.java",
    "javax/microedition/lcdui/Display.java",
    "javax/microedition/lcdui/Canvas.java",
    "javax/microedition/shell/MicroLoader.java",
    "javax/microedition/rms/RecordStore.java",
)

def git_revision(root: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()

def audit(root: Path) -> dict[str, object]:
    actual_revision = git_revision(root)
    if actual_revision != PINNED_REVISION:
        raise RuntimeError(
            f"Unexpected upstream source revision: {actual_revision}; "
            f"expected {PINNED_REVISION}"
        )

    source_root = root / JAVA_ROOT
    if not source_root.is_dir():
        raise RuntimeError(f"Java source directory is missing: {source_root}")

    java_files = sorted(source_root.rglob("*.java"))
    if not java_files:
        raise RuntimeError(f"No Java source files found under {source_root}")

    required_missing = [
        relative for relative in REQUIRED_FILES
        if not (source_root / relative).is_file()
    ]
    if required_missing:
        raise RuntimeError("Missing required boundary files: " + ", ".join(required_missing))

    compiled = {
        name: (re.compile(pattern), description)
        for name, (pattern, description) in PATTERNS.items()
    }
    findings: dict[str, list[dict[str, object]]] = {name: [] for name in PATTERNS}
    file_hashes: dict[str, str] = {}
    for path in java_files:
        relative = path.relative_to(source_root).as_posix()
        raw = path.read_bytes()
        source = raw.decode("utf-8")
        file_hashes[relative] = hashlib.sha256(raw).hexdigest()
        for line_number, line in enumerate(source.splitlines(), 1):
            for name, (pattern, _) in compiled.items():
                if pattern.search(line):
                    findings[name].append({
                        "path": relative,
                        "line": line_number,
                        "excerpt": line.strip()[:240],
                    })

    counts = {name: len(items) for name, items in findings.items()}
    by_file: dict[str, dict[str, int]] = {}
    for category, items in findings.items():
        for item in items:
            path = str(item["path"])
            by_file.setdefault(path, {})[category] = (
                by_file.setdefault(path, {}).get(category, 0) + 1
            )

    return {
        "status": "PASS",
        "audit_type": "read-only-worker-host-boundary-inventory",
        "upstream_repository": "nikita36078/J2ME-Loader",
        "expected_revision": PINNED_REVISION,
        "actual_revision": actual_revision,
        "java_files_inspected": len(java_files),
        "required_boundary_files": list(REQUIRED_FILES),
        "required_boundary_files_present": len(REQUIRED_FILES),
        "scope_note": (
            "Line-oriented regular-expression inventory across Java sources. "
            "It may count comments and misses indirect/reflection/native edges; "
            "it is not a Java AST/call-graph audit and does not prove isolation."
        ),
        "category_descriptions": {
            name: description for name, (_, description) in PATTERNS.items()
        },
        "counts": counts,
        "findings": findings,
        "files_with_findings": by_file,
        "source_sha256": file_hashes,
        "interpretation": (
            "PASS means the pinned source was read and the inventory completed. "
            "Non-zero findings are expected blockers to be retired, not a safety pass."
        ),
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--report", type=Path, help="optional JSON report destination")
    args = parser.parse_args()
    root = args.source_root.resolve()
    if not root.is_dir():
        raise RuntimeError(f"Source root does not exist: {root}")
    result = audit(root)
    rendered = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered, encoding="utf-8")
    print(
        "PASS: read-only worker/host boundary inventory "
        f"({result['java_files_inspected']} Java files; "
        f"{sum(result['counts'].values())} matching lines)"
    )
    for name, count in result["counts"].items():
        print(f"{name}: {count}")
    print(result["scope_note"])
    if args.report:
        print(f"JSON report: {args.report}")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
