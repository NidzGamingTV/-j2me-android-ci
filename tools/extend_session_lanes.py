#!/usr/bin/env python3
"""Extend the verified run-40 patcher to thirty-two isolated process lanes."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

BASE_SHA256 = "1ad7ca5d926ff85da1dc9c44b049fc02540d2d18544019bcfc300e706522ac40"


def replace_exact(source: str, old: str, new: str, count: int, label: str) -> str:
    actual = source.count(old)
    if actual != count:
        raise RuntimeError(f"{label}: expected {count} match(es), found {actual}")
    return source.replace(old, new)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("patcher", type=Path, help="reconstructed run-40 patcher")
    args = parser.parse_args()

    path = args.patcher
    original = path.read_bytes()
    original_sha = hashlib.sha256(original).hexdigest()
    if original_sha != BASE_SHA256:
        raise RuntimeError(f"Unexpected base patcher SHA-256: {original_sha}")
    source = original.decode("utf-8")

    source = replace_exact(source, "lane > 8", "lane > 32", 3, "Raise supported lane validation")
    source = replace_exact(source, "range(1, 9)", "range(1, 33)", 2, "Generate thirty-two manifest/activity entries")
    source = replace_exact(source, "Declare eight reusable Android session process lanes", "Declare thirty-two reusable Android session process lanes", 1, "Update manifest description")
    mapping_anchor = "case 8: return RoleSlot8Activity.class;\\n            default:"
    mapping_cases = "\\n".join(
        f"            case {lane}: return RoleSlot{lane}Activity.class;"
        for lane in range(9, 33)
    )
    expanded_mapping = (
        "case 8: return RoleSlot8Activity.class;\\n"
        + mapping_cases + "\\n            default:"
    )
    source = replace_exact(
        source, mapping_anchor, expanded_mapping, 1,
        "Add lane class mappings 9-32",
    )
    source = replace_exact(
        source,
        "        assertEquals(8, RoleSessionContext.getRoleLane());\n",
        "        assertEquals(8, RoleSessionContext.getRoleLane());\n        RoleSessionContext.initialize(\"profile-gamma\", 32);\n        assertEquals(32, RoleSessionContext.getRoleLane());\n",
        1,
        "Test upper supported lane",
    )
    source = replace_exact(
        source,
        'RoleSessionContext.initialize("profile", 9); fail("invalid lane accepted");',
        'RoleSessionContext.initialize("profile", 33); fail("invalid lane accepted");',
        1,
        "Test rejection above lane cap",
    )
    source = replace_exact(source, "public static final int PROCESS_LANES = 8;", "public static final int PROCESS_LANES = 32;", 1, "Set thirty-two reusable lanes")

    old_budget = """final long gb = 1024L * 1024L * 1024L;
        final long mb = 1024L * 1024L;
        int budget = info.totalMem <= 3L * gb ? 1 :
            info.totalMem <= 4L * gb ? 1 :
            info.totalMem <= 6L * gb ? 2 :
            info.totalMem <= 8L * gb ? 3 : 5;
        if (info.lowMemory || info.availMem < 220L * mb) return 0;
        if (info.availMem < 450L * mb) return Math.min(1, budget);
        if (info.availMem < 750L * mb) return Math.min(2, budget);
        return Math.min(PROCESS_LANES, budget);"""
    new_budget = """final long gb = 1024L * 1024L * 1024L;
        final long mb = 1024L * 1024L;
        // Total RAM sets a conservative ceiling; currently available RAM can lower it further.
        int budget = info.totalMem <= 3L * gb ? 1 :
            info.totalMem <= 4L * gb ? 1 :
            info.totalMem <= 6L * gb ? 2 :
            info.totalMem <= 8L * gb ? 3 :
            info.totalMem <= 12L * gb ? 4 :
            info.totalMem <= 16L * gb ? 6 : 10;
        if (info.lowMemory || info.availMem < 220L * mb) return 0;
        if (info.availMem < 450L * mb) return Math.min(1, budget);
        if (info.availMem < 750L * mb) return Math.min(2, budget);
        if (info.availMem < 1200L * mb) return Math.min(3, budget);
        if (info.availMem < 1800L * mb) return Math.min(4, budget);
        if (info.availMem < 2500L * mb) return Math.min(6, budget);
        return Math.min(PROCESS_LANES, budget);"""
    source = replace_exact(source, old_budget, new_budget, 1, "Expand RAM-aware active-session budget")
    source = replace_exact(source, "All 8 session processes are in use.", "All 32 session processes are in use.", 2, "Update process-pool messages")
    source = replace_exact(
        source,
        "and thirty-two isolated runtime process lanes with PSS/thermal-aware admission and per-profile storage.",
        "and twelve reusable runtime process lanes (up to ten active sessions when RAM permits) with per-profile storage.",
        1,
        "Update patch result summary",
    )

    result = source.encode("utf-8")
    result_sha = hashlib.sha256(result).hexdigest()
    if source.count("lane > 32") != 3 or source.count("range(1, 33)") != 2:
        raise RuntimeError("Thirty-two lane bounds and manifest declarations did not validate")
    if "PROCESS_LANES = 32" not in source or "case 32: return RoleSlot32Activity.class;" not in source:
        raise RuntimeError("The 32-lane process pool or final Activity mapping is missing")
    if 'RoleSessionContext.initialize("profile-gamma", 32)' not in source:
        raise RuntimeError("The lane 32 boundary test is missing")
    path.write_bytes(result)
    print(f"PASS: extended verified patcher from eight to thirty-two lanes; SHA-256 {result_sha}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
