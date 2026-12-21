#!/usr/bin/env python3
"""Read-only inventory of parent-Activity/J2ME and native callback boundaries.

This is a line-oriented source audit, not a Java/C++ parser or proof of safety.
It reports current coupling and global state so blockers can be retired
deliberately before a worker-mode host integration is enabled.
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
NATIVE_ROOT = Path("app/src/main/cpp")

JAVA_PATTERNS: dict[str, tuple[str, str]] = {
    "micro_activity_type_reference": (
        r"\bMicroActivity\b",
        "Typed references to the manifest-declared parent Activity.",
    ),
    "context_holder_activity_lookup": (
        r"\bContextHolder\s*\.\s*getActivity\s*\(",
        "Runtime code reaching through ContextHolder to the parent Activity.",
    ),
    "typed_displayable_host_bridge": (
        r"\bsetCurrent\s*\(\s*Displayable\b|\bDisplayable\s+getCurrent\s*\(",
        "Host/runtime API exposing child-loaded Displayable types.",
    ),
    "midlet_thread_static_lifecycle_call": (
        r"\bMidletThread\s*\.\s*(?:create|notifyDestroyed|notifyPaused|pauseApp|resumeApp|destroyApp)\s*\(",
        "Direct calls into static MIDlet lifecycle state.",
    ),
    "process_kill": (
        r"\bProcess\s*\.\s*killProcess\s*\(",
        "Process termination incompatible with worker-local teardown.",
    ),
    "global_java_property_write": (
        r"\bSystem\s*\.\s*setProperty\s*\(",
        "Process-global Java system-property mutation.",
    ),
    "context_holder_mutable_static": (
        r"\bstatic\s+(?:final\s+)?(?:WeakReference<MicroActivity>|MicroActivity|VirtualKeyboard|Display|VibrationController|ArrayList<ActivityResultListener>)(?=\s)",
        "Mutable ContextHolder state needing explicit host/worker ownership.",
    ),
    "app_class_loader_static_state": (
        r"\bprivate\s+static\s+(?:AppClassLoader|ZipFile|String|File)\s+(?:instance|zipFile|dataDir|oldResDir)\b",
        "Process-static resource-loader and data-directory state.",
    ),
    "app_class_loader_data_directory_read": (
        r"\bAppClassLoader\s*\.\s*getDataDir\s*\(",
        "Consumers of the AppClassLoader-selected RMS/private-data directory.",
    ),
    "midlet_system_static_property_map": (
        r"\bstatic\s+final\s+Map<String,\s*String>\s+PROPERTY\b",
        "J2ME System-property map; should be worker-owned.",
    ),
    "midlet_app_property_static_map": (
        r"\bstatic\s+Map<String,\s*String>\s+properties\b",
        "MIDlet application-property map; should be worker-owned.",
    ),
    "record_store_static_manager": (
        r"\bstatic\s+final\s+AndroidRecordStoreManager\s+recordStoreManager\b",
        "Static RMS manager; backing directory must be profile-isolated.",
    ),
}

NATIVE_PATTERNS: dict[str, tuple[str, str]] = {
    "native_detached_thread_creation": (
        r"\bstd\s*::\s*thread\b|\bpthread_create\s*\(",
        "Native-created asynchronous thread; Java ThreadLocal context is not inherited.",
    ),
    "native_jni_thread_attach": (
        r"\bAttachCurrentThread\s*\(",
        "Native thread attaching to ART and requiring an explicit worker identity.",
    ),
    "native_java_callback_invocation": (
        r"\bCall(?:Void|Object|Boolean|Int|Long)Method\s*\(",
        "JNI callback into Java that needs explicit worker routing/context binding.",
    ),
}

REQUIRED_FILES = (
    "javax/microedition/shell/MicroActivity.java",
    "javax/microedition/shell/MidletThread.java",
    "javax/microedition/util/ContextHolder.java",
    "javax/microedition/lcdui/Display.java",
    "javax/microedition/lcdui/Canvas.java",
    "javax/microedition/shell/MicroLoader.java",
    "javax/microedition/shell/AppClassLoader.java",
    "javax/microedition/shell/MidletSystem.java",
    "javax/microedition/midlet/MIDlet.java",
    "javax/microedition/rms/RecordStore.java",
    "javax/microedition/rms/impl/AndroidRecordStoreManager.java",
)
REQUIRED_NATIVE_FILES = ("mmapi_common/src/PlayerListener.cpp",)

def git_revision(root: Path) -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()

def scan_files(
    root: Path,
    files: list[Path],
    patterns: dict[str, tuple[str, str]],
) -> tuple[dict[str, list[dict[str, object]]], dict[str, str]]:
    compiled = {name: re.compile(pattern) for name, (pattern, _) in patterns.items()}
    findings: dict[str, list[dict[str, object]]] = {name: [] for name in patterns}
    hashes: dict[str, str] = {}
    for path in files:
        relative = path.relative_to(root).as_posix()
        raw = path.read_bytes()
        source = raw.decode("utf-8", errors="replace")
        hashes[relative] = hashlib.sha256(raw).hexdigest()
        for line_number, line in enumerate(source.splitlines(), 1):
            for name, pattern in compiled.items():
                if pattern.search(line):
                    findings[name].append({
                        "path": relative,
                        "line": line_number,
                        "excerpt": line.strip()[:240],
                    })
    return findings, hashes

def group_by_file(findings: dict[str, list[dict[str, object]]]) -> dict[str, dict[str, int]]:
    by_file: dict[str, dict[str, int]] = {}
    for category, items in findings.items():
        for item in items:
            path = str(item["path"])
            entry = by_file.setdefault(path, {})
            entry[category] = entry.get(category, 0) + 1
    return by_file

def audit(root: Path) -> dict[str, object]:
    actual_revision = git_revision(root)
    if actual_revision != PINNED_REVISION:
        raise RuntimeError(
            f"Unexpected upstream source revision: {actual_revision}; "
            f"expected {PINNED_REVISION}"
        )

    java_root = root / JAVA_ROOT
    native_root = root / NATIVE_ROOT
    if not java_root.is_dir():
        raise RuntimeError(f"Java source directory is missing: {java_root}")
    if not native_root.is_dir():
        raise RuntimeError(f"Native source directory is missing: {native_root}")

    java_files = sorted(java_root.rglob("*.java"))
    native_files = sorted(
        path for path in native_root.rglob("*")
        if path.is_file() and path.suffix.lower() in {".c", ".cc", ".cpp", ".cxx", ".h", ".hpp"}
    )
    if not java_files:
        raise RuntimeError(f"No Java source files found under {java_root}")
    if not native_files:
        raise RuntimeError(f"No native source files found under {native_root}")

    missing_java = [relative for relative in REQUIRED_FILES if not (java_root / relative).is_file()]
    if missing_java:
        raise RuntimeError("Missing required Java boundary files: " + ", ".join(missing_java))
    missing_native = [relative for relative in REQUIRED_NATIVE_FILES if not (native_root / relative).is_file()]
    if missing_native:
        raise RuntimeError("Missing required native boundary files: " + ", ".join(missing_native))

    java_findings, java_hashes = scan_files(root, java_files, JAVA_PATTERNS)
    native_findings, native_hashes = scan_files(root, native_files, NATIVE_PATTERNS)
    java_counts = {name: len(items) for name, items in java_findings.items()}
    native_counts = {name: len(items) for name, items in native_findings.items()}
    combined_findings = {**java_findings, **native_findings}
    combined_counts = {**java_counts, **native_counts}
    source_hashes = {**java_hashes, **native_hashes}

    return {
        "status": "PASS",
        "audit_type": "read-only-worker-host-and-native-boundary-inventory",
        "upstream_repository": "nikita36078/J2ME-Loader",
        "expected_revision": PINNED_REVISION,
        "actual_revision": actual_revision,
        "java_files_inspected": len(java_files),
        "native_files_inspected": len(native_files),
        "required_java_boundary_files": list(REQUIRED_FILES),
        "required_native_boundary_files": list(REQUIRED_NATIVE_FILES),
        "scope_note": (
            "Line-oriented regular-expression inventory across Java and native sources. "
            "It may count comments and misses indirect, reflection, generated, JNI-registration "
            "and callback edges; it is not an AST/call-graph audit and does not prove isolation."
        ),
        "category_descriptions": {
            **{name: description for name, (_, description) in JAVA_PATTERNS.items()},
            **{name: description for name, (_, description) in NATIVE_PATTERNS.items()},
        },
        "counts": combined_counts,
        "findings": combined_findings,
        "files_with_findings": group_by_file(combined_findings),
        "source_sha256": source_hashes,
        "interpretation": (
            "PASS means the pinned source was inventoried successfully. Non-zero findings "
            "are known architectural blockers/review points, not evidence that multi-worker "
            "runtime isolation has passed."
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
    total_matches = sum(result["counts"].values())
    print(
        "PASS: read-only worker host/native boundary inventory "
        f"({result['java_files_inspected']} Java files, "
        f"{result['native_files_inspected']} native files, "
        f"{total_matches} matching lines)"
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
