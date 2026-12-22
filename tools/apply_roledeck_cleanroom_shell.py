#!/usr/bin/env python3
"""Inject the independent RoleDeck Phase 1 shell into the pinned J2ME-Loader checkout."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "branding" / "RoleDeckCleanRoomShell.java"
ART_TEST_SOURCE = ROOT / "branding" / "SessionWorkerClassLoaderArtTest.java"
ADMISSION_SOURCE = ROOT / "branding" / "SessionWorkerAdmissionPolicy.java"
ADMISSION_TEST_SOURCE = ROOT / "branding" / "SessionWorkerAdmissionPolicyTest.java"
WORKER_FACTORY_SOURCE = ROOT / "branding" / "RoleDeckMidletWorkerFactory.java"
MAIN_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/MainActivity.java")
LAYOUT_REL = pathlib.Path("app/src/main/res/layout/activity_main.xml")
ADAPTER_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/applist/AppsListAdapter.java")
DEST_REL = pathlib.Path("app/src/main/java/ru/playsoftware/j2meloader/RoleDeckCleanRoomShell.java")
ANCHOR = "\t\tpreferences = PreferenceManager.getDefaultSharedPreferences(this);"
INJECTION = "\t\tRoleDeckCleanRoomShell.attach(this);\n" + ANCHOR


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one anchor, found {count}")
    return text.replace(old, new, 1)


def apply(engine: pathlib.Path) -> None:
    main = engine / MAIN_REL
    layout = engine / LAYOUT_REL
    adapter = engine / ADAPTER_REL
    dest = engine / DEST_REL
    for path in (main, layout, adapter):
        if not path.is_file():
            raise FileNotFoundError(path)

    main_text = main.read_text(encoding="utf-8")
    if "RoleDeckCleanRoomShell.attach(this);" not in main_text:
        main_text = replace_once(main_text, ANCHOR, INJECTION, "MainActivity install hook")

    layout_text = layout.read_text(encoding="utf-8")
    old_height = 'android:layout_height="match_parent" />'
    new_height = 'android:layout_height="0dp"\n        android:layout_weight="1" />'
    if 'android:id="@+id/container"' in layout_text and 'android:layout_weight="1"' not in layout_text:
        # Scope the one replacement to the container node only.
        start = layout_text.index('android:id="@+id/container"')
        end = layout_text.index("/>", start) + 2
        block = layout_text[start:end]
        if old_height not in block:
            raise RuntimeError("activity_main.xml: expected container height anchor was not found")
        layout_text = layout_text[:start] + block.replace(old_height, new_height, 1) + layout_text[end:]
    elif 'android:id="@+id/container"' not in layout_text:
        raise RuntimeError("activity_main.xml: container anchor was not found")

    adapter_text = adapter.read_text(encoding="utf-8")
    launch_call = "Config.startApp(v.getContext(), item.getTitle(), item.getPathExt(), false);"
    assignment_call = (
        "if (!ru.playsoftware.j2meloader.RoleDeckCleanRoomShell.trySelectGame("
        "v.getContext(), item.getId(), item.getTitle(), item.getPathExt())) {\n"
        "                    " + launch_call + "\n"
        "                }"
    )
    if "RoleDeckCleanRoomShell.trySelectGame(" not in adapter_text:
        adapter_text = replace_once(
            adapter_text, launch_call, assignment_call, "Game Library session assignment hook"
        )

    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    main.write_text(main_text, encoding="utf-8")
    layout.write_text(layout_text, encoding="utf-8")
    adapter.write_text(adapter_text, encoding="utf-8")

    art_test = engine / "app/src/androidTest/java/ru/playsoftware/j2meloader/sessions/SessionWorkerClassLoaderArtTest.java"
    admission = engine / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionWorkerAdmissionPolicy.java"
    admission_test = engine / "app/src/test/java/ru/playsoftware/j2meloader/sessions/SessionWorkerAdmissionPolicyTest.java"
    worker_factory = engine / "app/src/main/java/javax/microedition/shell/RoleDeckMidletWorkerFactory.java"
    for target, source in (
        (art_test, ART_TEST_SOURCE),
        (admission, ADMISSION_SOURCE),
        (admission_test, ADMISSION_TEST_SOURCE),
        (worker_factory, WORKER_FACTORY_SOURCE),
    ):
        if not source.is_file():
            raise FileNotFoundError(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")

    print("PASS: installed session-to-library game assignment, ART classloader test, and worker memory/thermal gate")


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: apply_roledeck_cleanroom_shell.py <j2me-loader-checkout>", file=sys.stderr)
        return 2
    apply(pathlib.Path(sys.argv[1]).resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
