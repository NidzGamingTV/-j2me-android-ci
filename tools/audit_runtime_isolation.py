#!/usr/bin/env python3
"""Read-only guard for known process-static J2ME runtime isolation hotspots.

This is a pinned-source anchor audit, not a complete Java AST/static-field scan.
It makes the RFC's known shared-state inventory an executable CI review gate.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

PINNED_REVISION = "4c6da8438d9226973820b3de902f35efc225d952"

# Each marker is an intentionally narrow source anchor. A changed/missing
# marker forces a human review of the runtime-isolation RFC before patching.
ANCHORS: dict[str, dict[str, tuple[str, ...]]] = {
    "app/src/main/java/javax/microedition/shell/AppClassLoader.java": {
        "loader_and_resource_globals": (
            "private static AppClassLoader instance;",
            "private static ZipFile zipFile;",
            "private static String dataDir;",
            "private static File oldResDir;",
        ),
        "resource_entry_points": (
            "public static void setDataDir(File appDir)",
            "public static InputStream getResourceAsStream(Class<?> resClass, String resName)",
            "private static byte[] getResourceBytes(String name)",
        ),
    },
    "app/src/main/java/javax/microedition/shell/MidletThread.java": {
        "lifecycle_globals": (
            "public static String[] startAfterDestroy;",
            "private static MidletThread instance;",
        ),
        "lifecycle_entry_points": (
            "static void create(MicroLoader microLoader, String mainClass)",
            "public static void notifyDestroyed()",
            "public static void resumeApp()",
            "static void destroyApp()",
        ),
    },
    "app/src/main/java/javax/microedition/lcdui/Display.java": {
        "display_and_input_globals": (
            "private static Display instance;",
            "static EventQueue queue = new EventQueue();",
            "private static boolean multiTouchSupported;",
            "private static String pointerNumber;",
        ),
        "display_entry_points": (
            "public static Display getDisplay(MIDlet midlet)",
            "public static void postEvent(Event event)",
            "public static void initDisplay()",
        ),
    },
    "app/src/main/java/javax/microedition/lcdui/Canvas.java": {
        "renderer_and_input_globals": (
            "private static boolean filter;",
            "private static boolean touchInput;",
            "private static int graphicsMode;",
            "private static ShaderInfo shaderFilter;",
            "private static boolean parallelRedraw;",
            "private static boolean forceFullscreen;",
            "private static boolean showFps;",
            "private static int backgroundColor;",
            "private static int scaleRatio;",
            "private static int fpsLimit;",
            "private static boolean screenshotRawMode;",
            "private static int scaleType;",
            "private static int screenGravity;",
        ),
    },
    "app/src/main/java/javax/microedition/shell/MidletSystem.java": {
        "midlet_system_properties": (
            "private static final Map<String, String> PROPERTY = new HashMap<>();",
            "static void setProperty(String key, String value)",
            "public static String getProperty(String key)",
        ),
    },
    "app/src/main/java/javax/microedition/midlet/MIDlet.java": {
        "midlet_application_properties": (
            "private static Map<String, String> properties;",
            "public static void initProps(Map<String, String> p)",
            "public String getAppProperty(String key)",
        ),
    },
    "app/src/main/java/javax/microedition/rms/RecordStore.java": {
        "record_store_manager": (
            "private static final AndroidRecordStoreManager recordStoreManager = new AndroidRecordStoreManager();",
            "public static RecordStore openRecordStore(String recordStoreName, boolean createIfNecessary)",
        ),
    },
    "app/src/main/java/ru/playsoftware/j2meloader/config/Config.java": {
        "runtime_directory_globals": (
            "private static String emulatorDir;",
            "private static String dataDir;",
            "private static String configsDir;",
            "private static String profilesDir;",
            "private static String appDir;",
            "private static void initDirs(String path)",
        ),
    },
}


def git_revision(root: Path) -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def audit(root: Path) -> dict[str, object]:
    actual_revision = git_revision(root)
    if actual_revision != PINNED_REVISION:
        raise RuntimeError(
            "Unexpected upstream source revision: "
            f"{actual_revision}; expected {PINNED_REVISION}"
        )

    file_results: list[dict[str, object]] = []
    failures: list[str] = []
    total_markers = 0

    for relative_path, groups in ANCHORS.items():
        path = root / relative_path
        if not path.is_file():
            failures.append(f"missing source file: {relative_path}")
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        source = "\n".join(lines)
        group_results: list[dict[str, object]] = []

        for group_name, markers in groups.items():
            marker_results: list[dict[str, object]] = []
            for marker in markers:
                locations = [
                    index + 1 for index, line in enumerate(lines)
                    if marker in line
                ]
                found = bool(locations)
                total_markers += 1
                marker_results.append({
                    "marker": marker,
                    "found": found,
                    "line_numbers": locations,
                })
                if not found:
                    failures.append(f"{relative_path}: missing anchor: {marker}")
            group_results.append({
                "group": group_name,
                "markers": marker_results,
            })

        file_results.append({
            "path": relative_path,
            "sha256": __import__("hashlib").sha256(
                source.encode("utf-8")
            ).hexdigest(),
            "groups": group_results,
        })

    return {
        "status": "PASS" if not failures else "FAIL",
        "audit_type": "pinned-source-anchor-audit",
        "scope_note": (
            "Verifies known RFC anchors only; it is not a complete Java AST "
            "scan and does not prove runtime isolation."
        ),
        "upstream_repository": "nikita36078/J2ME-Loader",
        "expected_revision": PINNED_REVISION,
        "actual_revision": actual_revision,
        "files_expected": len(ANCHORS),
        "files_inspected": len(file_results),
        "markers_expected": total_markers,
        "failures": failures,
        "files": file_results,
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
        f"{result['status']}: pinned runtime isolation anchor audit "
        f"({result['files_inspected']}/{result['files_expected']} files, "
        f"{result['markers_expected']} markers)"
    )
    print(f"Upstream revision: {result['actual_revision']}")
    print(result["scope_note"])
    for failure in result["failures"]:
        print(f"FAIL: {failure}", file=sys.stderr)
    if args.report:
        print(f"JSON report: {args.report}")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
