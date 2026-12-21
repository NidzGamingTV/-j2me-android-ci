#!/usr/bin/env python3
"""Unit tests for the worker/host source-boundary inventory."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_worker_host_boundary as audit  # noqa: E402


class WorkerHostBoundaryAuditTest(unittest.TestCase):
    def make_fixture(self, root: Path) -> list[Path]:
        paths: list[Path] = []
        source_root = root / audit.JAVA_ROOT
        for relative in audit.REQUIRED_FILES:
            path = source_root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("package fixture;\nclass Empty {}\n", encoding="utf-8")
            paths.append(path)
        native = root / audit.NATIVE_ROOT / audit.REQUIRED_NATIVE_FILES[0]
        native.parent.mkdir(parents=True, exist_ok=True)
        native.write_text("void callback() {}\\n", encoding="utf-8")
        paths.append(native)
        return paths

    def run_audit(self, root: Path) -> dict[str, object]:
        with mock.patch.object(
            audit, "git_revision", return_value=audit.PINNED_REVISION
        ):
            return audit.audit(root)

    def test_finds_parent_activity_typed_calls_and_process_kill(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = self.make_fixture(root)
            micro_activity = next(p for p in paths if p.name == "MicroActivity.java")
            micro_activity.write_text(
                "import javax.microedition.shell.MicroActivity;\n"
                "class Host {\n"
                "  private MicroActivity activity;\n"
                "  void show(javax.microedition.lcdui.Displayable item) { }\n"
                "}\n",
                encoding="utf-8",
            )
            midlet_thread = next(p for p in paths if p.name == "MidletThread.java")
            midlet_thread.write_text(
                "class MidletThread {\n"
                "  void stop() { Process.killProcess(Process.myPid()); }\n"
                "}\n",
                encoding="utf-8",
            )
            context_holder = next(p for p in paths if p.name == "ContextHolder.java")
            context_holder.write_text(
                "class ContextHolder {\n"
                "  static WeakReference<MicroActivity> currentActivity;\n"
                "  void callback() { ContextHolder.getActivity(); }\n"
                "}\n",
                encoding="utf-8",
            )

            result = self.run_audit(root)
            counts = result["counts"]
            self.assertEqual("PASS", result["status"])
            self.assertGreaterEqual(counts["micro_activity_type_reference"], 2)
            self.assertEqual(1, counts["process_kill"])
            self.assertEqual(1, counts["context_holder_activity_lookup"])
            self.assertEqual(1, counts["context_holder_mutable_static"])

    def test_inventory_covers_java_files_beyond_required_host_files(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = self.make_fixture(root)
            extra = root / audit.JAVA_ROOT / "com/example/game/Game.java"
            extra.parent.mkdir(parents=True)
            extra.write_text(
                "class Game { void x() { System.setProperty(\"user.home\", \"x\"); } }\n",
                encoding="utf-8",
            )
            result = self.run_audit(root)
            self.assertEqual(len(audit.REQUIRED_FILES) + 1, result["java_files_inspected"])
            self.assertEqual(1, result["counts"]["global_java_property_write"])
            self.assertEqual("Game.java", Path(
                result["findings"]["global_java_property_write"][0]["path"]
            ).name)

    def test_inventories_native_thread_and_jni_callbacks(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = self.make_fixture(root)
            native = paths[-1]
            native.write_text(
                "void callback() { std::thread worker; env->AttachCurrentThread(&env, nullptr); "
                "env->CallVoidMethod(listener, method); }\\n",
                encoding="utf-8",
            )
            result = self.run_audit(root)
            self.assertEqual(1, result["native_files_inspected"])
            self.assertEqual(1, result["counts"]["native_detached_thread_creation"])
            self.assertEqual(1, result["counts"]["native_jni_thread_attach"])
            self.assertEqual(1, result["counts"]["native_java_callback_invocation"])

    def test_source_files_are_not_modified(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = self.make_fixture(root)
            before = {p: p.read_bytes() for p in paths}
            self.run_audit(root)
            after = {p: p.read_bytes() for p in paths}
            self.assertEqual(before, after)

    def test_missing_required_file_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = self.make_fixture(root)
            paths[0].unlink()
            with mock.patch.object(
                audit, "git_revision", return_value=audit.PINNED_REVISION
            ):
                with self.assertRaisesRegex(RuntimeError, "Missing required Java boundary files"):
                    audit.audit(root)

    def test_unexpected_upstream_revision_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_fixture(root)
            with mock.patch.object(audit, "git_revision", return_value="0" * 40):
                with self.assertRaisesRegex(
                    RuntimeError, "Unexpected upstream source revision"
                ):
                    audit.audit(root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
