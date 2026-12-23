#!/usr/bin/env python3
"""Install the default-process RoleDeck host Activity without changing :midlet fallback."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOST_SOURCE = ROOT / "branding" / "RoleDeckHostActivity.java"
PROCESS_TEST_SOURCE = ROOT / "branding" / "RoleDeckHostProcessManifestTest.java"
WORKER_TEST_SOURCE = ROOT / "branding" / "RoleDeckWorkerTestMidlet.java"
WORKER_TEST_B_SOURCE = ROOT / "branding" / "RoleDeckWorkerTestMidletB.java"
TWO_WORKER_TEST_SOURCE = ROOT / "branding" / "RoleDeckTwoWorkerInstrumentationTest.java"
MANIFEST_REL = pathlib.Path("app/src/main/AndroidManifest.xml")
MICRO_ACTIVITY_REL = pathlib.Path("app/src/main/java/javax/microedition/shell/MicroActivity.java")
HOST_REL = pathlib.Path(
    "app/src/main/java/ru/playsoftware/j2meloader/sessions/RoleDeckHostActivity.java"
)
PROCESS_TEST_REL = pathlib.Path(
    "app/src/androidTest/java/ru/playsoftware/j2meloader/sessions/RoleDeckHostProcessManifestTest.java"
)
WORKER_TEST_REL = pathlib.Path(
    "app/src/androidTest/java/test/worker/RoleDeckWorkerTestMidlet.java"
)
WORKER_TEST_B_REL = pathlib.Path(
    "app/src/androidTest/java/test/worker/RoleDeckWorkerTestMidletB.java"
)
TWO_WORKER_TEST_REL = pathlib.Path(
    "app/src/androidTest/java/ru/playsoftware/j2meloader/sessions/RoleDeckTwoWorkerInstrumentationTest.java"
)

HOST_MANIFEST = """        <activity
            android:name=".sessions.RoleDeckHostActivity"
            android:configChanges="orientation|screenSize|keyboardHidden|screenLayout|smallestScreenSize|uiMode"
            android:exported="false"
            android:launchMode="singleTask"
            android:theme="@style/AppTheme.NoActionBar" />
"""
LEGACY_PROCESS_GUARD = 'android:process=":midlet"'


def replace_once(text: str, old: str, new: str, label: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one anchor, found {count}")
    return text.replace(old, new, 1)


def apply(engine: pathlib.Path) -> None:
    manifest = engine / MANIFEST_REL
    micro = engine / MICRO_ACTIVITY_REL
    host = engine / HOST_REL
    process_test = engine / PROCESS_TEST_REL
    for path in (manifest, micro):
        if not path.is_file():
            raise FileNotFoundError(path)
    for source in (HOST_SOURCE, PROCESS_TEST_SOURCE, WORKER_TEST_SOURCE, WORKER_TEST_B_SOURCE, TWO_WORKER_TEST_SOURCE):
        if not source.is_file():
            raise FileNotFoundError(f"RoleDeck shared host source/test is missing: {source}")

    manifest_text = manifest.read_text(encoding="utf-8")
    if LEGACY_PROCESS_GUARD not in manifest_text:
        raise RuntimeError("legacy MicroActivity :midlet process fallback declaration is missing")
    if "android:name=\".sessions.RoleDeckHostActivity\"" not in manifest_text:
        anchor = '        <activity android:name=".settings.SettingsActivity"'
        manifest_text = replace_once(
            manifest_text, anchor, HOST_MANIFEST + anchor,
            "default-process RoleDeck host manifest entry"
        )

    micro_text = micro.read_text(encoding="utf-8")
    class_anchor = (
        "public class MicroActivity extends AppCompatActivity "
        "implements SessionWorkerHostController.HostCallbacks {"
    )
    if "EXTRA_ROLEDECK_HOST_MODE" not in micro_text:
        micro_text = replace_once(
            micro_text, class_anchor,
            class_anchor + '\n\tpublic static final String EXTRA_ROLEDECK_HOST_MODE = '
            + '"ru.playsoftware.j2meloader.extra.ROLEDECK_WORKER_HOST";',
            "host-only MicroActivity intent constant"
        )

    # The multi-role patcher inserts RoleSessionContext initialization between
    # getIntent() and the flavor branch. Anchor only on the stable declaration.
    on_create_anchor = '\t\tIntent intent = getIntent();\n'
    on_create_replacement = (
        on_create_anchor
        + '\t\tif (intent.getBooleanExtra(EXTRA_ROLEDECK_HOST_MODE, false)) {\n'
        + '\t\t\tappName = "RoleDeck";\n'
        + '\t\t\tappPath = "";\n'
        + '\t\t\treturn;\n'
        + '\t\t}\n'
    )
    if "getBooleanExtra(EXTRA_ROLEDECK_HOST_MODE, false)" not in micro_text:
        micro_text = replace_once(
            micro_text, on_create_anchor, on_create_replacement,
            "host-only early return before legacy MicroLoader initialization"
        )

    host.parent.mkdir(parents=True, exist_ok=True)
    process_test.parent.mkdir(parents=True, exist_ok=True)
    worker_test = engine / WORKER_TEST_REL
    worker_test_b = engine / WORKER_TEST_B_REL
    two_worker_test = engine / TWO_WORKER_TEST_REL
    worker_test.parent.mkdir(parents=True, exist_ok=True)
    worker_test_b.parent.mkdir(parents=True, exist_ok=True)
    two_worker_test.parent.mkdir(parents=True, exist_ok=True)
    host.write_text(HOST_SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    process_test.write_text(PROCESS_TEST_SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    worker_test.write_text(WORKER_TEST_SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    worker_test_b.write_text(WORKER_TEST_B_SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    two_worker_test.write_text(TWO_WORKER_TEST_SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    manifest.write_text(manifest_text, encoding="utf-8")
    micro.write_text(micro_text, encoding="utf-8")
    print("PASS: default-process host, legacy :midlet fallback, and two-MIDlet Android integration fixtures installed")


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: apply_roledeck_shared_host.py <j2me-loader-checkout>", file=sys.stderr)
        return 2
    apply(pathlib.Path(sys.argv[1]).resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
