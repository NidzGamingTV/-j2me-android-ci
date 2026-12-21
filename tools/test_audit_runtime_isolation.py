#!/usr/bin/env python3
"""Unit tests for the read-only runtime isolation anchor audit."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_runtime_isolation as audit  # noqa: E402


class RuntimeIsolationAuditTest(unittest.TestCase):
    def make_fixture(self, root: Path) -> list[Path]:
        paths: list[Path] = []
        for relative_path, groups in audit.ANCHORS.items():
            path = root / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            markers = [
                marker
                for group_markers in groups.values()
                for marker in group_markers
            ]
            path.write_text("\n".join(markers) + "\n", encoding="utf-8")
            paths.append(path)
        return paths

    def run_audit(self, root: Path) -> dict[str, object]:
        with mock.patch.object(
            audit, "git_revision", return_value=audit.PINNED_REVISION
        ):
            return audit.audit(root)

    def test_all_known_anchors_pass(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.make_fixture(root)
            result = self.run_audit(root)
            self.assertEqual("PASS", result["status"])
            self.assertEqual(len(audit.ANCHORS), result["files_inspected"])
            self.assertGreater(result["markers_expected"], 0)
            self.assertEqual([], result["failures"])

    def test_missing_anchor_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = self.make_fixture(root)
            content = paths[0].read_text(encoding="utf-8")
            first_marker = next(
                marker
                for groups in next(iter(audit.ANCHORS.values())).values()
                for marker in groups
            )
            paths[0].write_text(
                content.replace(first_marker, "", 1), encoding="utf-8"
            )
            result = self.run_audit(root)
            self.assertEqual("FAIL", result["status"])
            self.assertTrue(result["failures"])

    def test_source_files_are_not_modified(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            paths = self.make_fixture(root)
            before = {path: path.read_bytes() for path in paths}
            self.run_audit(root)
            after = {path: path.read_bytes() for path in paths}
            self.assertEqual(before, after)

    def test_unexpected_upstream_revision_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with mock.patch.object(
                audit, "git_revision", return_value="0" * 40
            ):
                with self.assertRaisesRegex(
                    RuntimeError, "Unexpected upstream source revision"
                ):
                    audit.audit(root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
