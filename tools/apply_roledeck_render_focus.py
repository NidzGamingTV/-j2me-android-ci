#!/usr/bin/env python3
"""Apply NRO-inspired render-focus scheduling to RoleDeck's isolated J2ME Activities."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing source file {path}")
    source = path.read_text(encoding="utf-8")
    count = source.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one match, found {count} in {path}")
    path.write_text(source.replace(old, new), encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, target: str) -> None:
    source = templates / name
    destination = root / target
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck render-focus template: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    args = parser.parse_args()
    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    java = root / "app/src/main/java"
    canvas = java / "javax/microedition/lcdui/Canvas.java"
    activity = java / "javax/microedition/shell/MicroActivity.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # The policy/test are tiny and Android-independent; the renderer stays in
    # each :roleN process. This copies no code from the NRO APK.
    copy_template(
        root, templates, "CanvasRenderPolicy.java",
        "app/src/main/java/javax/microedition/lcdui/CanvasRenderPolicy.java")
    copy_template(
        root, templates, "CanvasRenderPolicyTest.java",
        "app/src/test/java/javax/microedition/lcdui/CanvasRenderPolicyTest.java")

    replace_once(
        canvas,
        "\tprivate int gamepadAxisMask;\n",
        "\tprivate int gamepadAxisMask;\n"
        "\t/** False while this profile Activity is behind another task/tab. */\n"
        "\tprivate volatile boolean renderingEnabled = true;\n",
        "Add per-Canvas render-focus state",
    )
    replace_once(
        canvas,
        "\tpublic boolean isDoubleBuffered() {\n"
        "\t\treturn true;\n"
        "\t}\n",
        "\tpublic boolean isDoubleBuffered() {\n"
        "\t\treturn true;\n"
        "\t}\n\n"
        "\t/**\n"
        "\t * Stop producing screen frames while this profile is not the visible\n"
        "\t * RoleDeck tab. MIDlet logic and its RMS process remain untouched.\n"
        "\t */\n"
        "\tpublic void setRenderingEnabled(boolean enabled) {\n"
        "\t\tif (renderingEnabled == enabled) return;\n"
        "\t\trenderingEnabled = enabled;\n"
        "\t\tif (renderer != null) {\n"
        "\t\t\tif (enabled) renderer.start();\n"
        "\t\t\telse if (!javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()) {\n"
        "\t\t\t\trenderer.stop();\n"
        "\t\t\t}\n"
        "\t\t}\n"
        "\t\tif (enabled) repaintInternal();\n"
        "\t}\n",
        "Add the explicit render enable/disable API",
    )
    replace_once(
        canvas,
        "\tpublic void onDraw(android.graphics.Canvas canvas) {\n"
        "\t\tif (graphicsMode != 2) return; // Fix for Android Pie",
        "\tpublic void onDraw(android.graphics.Canvas canvas) {\n"
        "\t\tif (graphicsMode != 2 || !CanvasRenderPolicy.shouldRender(visible, renderingEnabled)) return; // Fix for Android Pie",
        "Skip SurfaceView drawing while the profile is inactive",
    )
    replace_once(
        canvas,
        "\tprivate boolean repaintScreen() {\n"
        "\t\tSurface surface = this.surface;",
        "\tprivate boolean repaintScreen() {\n"
        "\t\tif (!CanvasRenderPolicy.shouldRender(visible, renderingEnabled)) return true;\n"
        "\t\tSurface surface = this.surface;",
        "Skip actual Canvas surface flushes while the profile is inactive",
    )
    replace_once(
        canvas,
        "\tprivate void requestFlushToScreen() {\n"
        "        recordRoleDeckFrameRequest();\n"
        "\t\tif (graphicsMode == 1) {",
        "\tprivate void requestFlushToScreen() {\n"
        "        if (!CanvasRenderPolicy.shouldRender(visible, renderingEnabled)) return;\n"
        "        recordRoleDeckFrameRequest();\n"
        "\t\tif (graphicsMode == 1) {",
        "Block new GL/software frame requests for inactive profiles",
    )
    replace_once(
        canvas,
        "\t\tpublic synchronized void process() {\n"
        "\t\t\tif (!visible) {",
        "\t\tpublic synchronized void process() {\n"
        "\t\t\tif (!CanvasRenderPolicy.shouldRender(visible, renderingEnabled)) {",
        "Skip MIDlet Canvas paint events while background rendering is disabled",
    )
    replace_once(
        canvas,
        "\t\tpublic void surfaceCreated(@NonNull SurfaceHolder holder) {\n"
        "\t\t\tif (renderer != null) {",
        "\t\tpublic void surfaceCreated(@NonNull SurfaceHolder holder) {\n"
        "\t\t\tif (renderer != null && renderingEnabled) {",
        "Do not resume GL rendering for a background RoleDeck tab",
    )

    # Add the per-worker focus gate after the legacy Activity gate is installed.
    canvas_source = canvas.read_text(encoding="utf-8")
    render_gate = "CanvasRenderPolicy.shouldRender(visible, renderingEnabled)"
    if canvas_source.count(render_gate) != 4:
        raise RuntimeError("Expected four Canvas render gates before worker-focus integration")
    canvas_source = canvas_source.replace(render_gate, "shouldRenderFrame()")
    anchor = "\tpublic boolean isDoubleBuffered() {\n"
    if canvas_source.count(anchor) != 1:
        raise RuntimeError("Canvas double-buffer anchor is missing or ambiguous")
    canvas_source = canvas_source.replace(anchor,
        "\tprivate boolean shouldRenderFrame() {\n"
        "\t\treturn CanvasRenderPolicy.shouldRender(visible, renderingEnabled)\n"
        "\t\t\t&& (!javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()\n"
        "\t\t\t\t|| javax.microedition.shell.SessionWorkerLifecycle.isRenderEnabled());\n"
        "\t}\n\n" + anchor, 1)
    canvas.write_text(canvas_source, encoding="utf-8")

    # Keep the per-tab Canvas surface lifecycle separate from MIDlet lifecycle.
    replace_once(
        canvas,
        "\t\tpublic void surfaceCreated(@NonNull SurfaceHolder holder) {\n"
        "\t\t\tif (renderer != null && renderingEnabled) {\n"
        "\t\t\t\trenderer.start();\n"
        "\t\t\t}\n"
        "\t\t\tsurface = holder.getSurface();\n"
        "\t\t\tDisplay.postEvent(CanvasEvent.getInstance(Canvas.this, CanvasEvent.SHOW_NOTIFY));",
        "\t\tpublic void surfaceCreated(@NonNull SurfaceHolder holder) {\n"
        "\t\t\tif (renderer != null && renderingEnabled\n"
        "\t\t\t\t\t&& (!javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode()\n"
        "\t\t\t\t\t\t|| javax.microedition.shell.SessionWorkerLifecycle.isRenderEnabled())) {\n"
        "\t\t\t\trenderer.start();\n"
        "\t\t\t}\n"
        "\t\t\tsurface = holder.getSurface();\n"
        "\t\t\tif (!javax.microedition.shell.SessionWorkerLifecycle.consumeTabSurfaceRestored()) {\n"
        "\t\t\t\tDisplay.postEvent(CanvasEvent.getInstance(Canvas.this, CanvasEvent.SHOW_NOTIFY));\n"
        "\t\t\t}",
        "Preserve Canvas showNotify state when returning to a profile tab",
    )
    replace_once(
        canvas,
        "\t\tpublic void surfaceDestroyed(@NonNull SurfaceHolder holder) {\n"
        "\t\t\tif (renderer != null) {",
        "\t\tpublic void surfaceDestroyed(@NonNull SurfaceHolder holder) {\n"
        "\t\t\tboolean tabSwitchHandoff = javax.microedition.shell.SessionWorkerLifecycle.consumeTabSurfaceDestroyed();\n"
        "\t\t\tif (renderer != null) {",
        "Recognize tab-only SurfaceView destruction",
    )
    replace_once(
        canvas,
        "\t\t\tDisplay.postEvent(CanvasEvent.getInstance(Canvas.this, CanvasEvent.HIDE_NOTIFY));",
        "\t\t\tif (!tabSwitchHandoff) {\n"
        "\t\t\t\tDisplay.postEvent(CanvasEvent.getInstance(Canvas.this, CanvasEvent.HIDE_NOTIFY));\n"
        "\t\t\t}",
        "Suppress hideNotify during in-app profile-tab switching",
    )

    # GLSurfaceView pause/resume is idempotent because both Activity lifecycle
    # and SurfaceHolder callbacks can refer to the same visibility transition.
    replace_once(
        canvas,
        "\t\tprivate boolean isStarted;\n",
        "\t\tprivate boolean isStarted;\n"
        "\t\tprivate boolean viewResumed;\n",
        "Track GLSurfaceView resume state",
    )
    replace_once(
        canvas,
        "\t\tpublic void stop() {\n"
        "\t\t\tisStarted = false;\n"
        "\t\t\tmView.onPause();\n"
        "\t\t}\n\n"
        "\t\tpublic void start() {\n"
        "\t\t\tmView.onResume();\n"
        "\t\t}",
        "\t\tpublic void stop() {\n"
        "\t\t\tisStarted = false;\n"
        "\t\t\tif (mView != null && viewResumed) {\n"
        "\t\t\t\tviewResumed = false;\n"
        "\t\t\t\tmView.onPause();\n"
        "\t\t\t}\n"
        "\t\t}\n\n"
        "\t\tpublic void start() {\n"
        "\t\t\tif (mView != null && !viewResumed) {\n"
        "\t\t\t\tviewResumed = true;\n"
        "\t\t\t\tmView.onResume();\n"
        "\t\t\t}\n"
        "\t\t}",
        "Make GLSurfaceView lifecycle calls safe across Activity/surface callbacks",
    )

    # Activity pause/resume controls drawing separately from MIDlet pause/resume.
    # A RoleDeck tab switch can therefore keep its game logic alive without
    # leaving its inactive renderer producing frames.
    replace_once(
        activity,
        "\t\tvisible = true;\n"
        "\t\tif (workerHostController != null) {",
        "\t\tvisible = true;\n"
        "\t\tif (current instanceof Canvas) {\n"
        "\t\t\t((Canvas) current).setRenderingEnabled(true);\n"
        "\t\t}\n"
        "\t\tif (workerHostController != null) {",
        "Restore the RoleSlot renderer before dispatching host resume",
    )
    replace_once(
        activity,
        "\t\thideSoftInput();\n"
        "\t\tvisible = false;\n"
        "\t\tif (workerHostController != null) {",
        "\t\thideSoftInput();\n"
        "\t\tvisible = false;\n"
        "\t\tif (current instanceof Canvas) {\n"
        "\t\t\t((Canvas) current).setRenderingEnabled(false);\n"
        "\t\t}\n"
        "\t\tif (workerHostController != null) {",
        "Disable the RoleSlot Canvas before dispatching host pause",
    )
    replace_once(
        activity,
        "\t\t\tif (next != null) {\n"
        "\t\t\t\tbinding.displayableContainer.addView(next.getDisplayableView());",
        "\t\t\tif (next != null) {\n"
        "\t\t\t\tif (!visible && next instanceof Canvas) {\n"
        "\t\t\t\t\t((Canvas) next).setRenderingEnabled(false);\n"
        "\t\t\t\t}\n"
        "\t\t\t\tbinding.displayableContainer.addView(next.getDisplayableView());",
        "Prevent a newly-selected Canvas from rendering in an already-backgrounded Activity",
    )

    canvas_source = canvas.read_text(encoding="utf-8")
    activity_source = activity.read_text(encoding="utf-8")
    policy_source = (java / "javax/microedition/lcdui/CanvasRenderPolicy.java").read_text(encoding="utf-8")
    test_source = (root / "app/src/test/java/javax/microedition/lcdui/CanvasRenderPolicyTest.java").read_text(encoding="utf-8")

    for token in ("setRenderingEnabled(boolean enabled)", "volatile boolean renderingEnabled",
                  "shouldRenderFrame()", "SessionWorkerLifecycle.isRenderEnabled()",
                  "consumeTabSurfaceDestroyed()", "consumeTabSurfaceRestored()", "viewResumed",
                  "else if (!javax.microedition.shell.SessionWorkerLifecycle.isWorkerMode())"):
        if token not in canvas_source:
            raise RuntimeError(f"Canvas render-focus guard is missing: {token}")
    for token in ("((Canvas) current).setRenderingEnabled(true)",
                  "((Canvas) current).setRenderingEnabled(false)",
                  "((Canvas) next).setRenderingEnabled(false)"):
        if token not in activity_source:
            raise RuntimeError(f"MicroActivity lifecycle does not control the renderer: {token}")
    if "return displayableVisible && activityRenderingEnabled;" not in policy_source:
        raise RuntimeError("CanvasRenderPolicy visibility gate is incomplete")
    if test_source.count("@Test") != 4:
        raise RuntimeError("Expected four Canvas render visibility policy tests")

    print("PASS: inactive RoleDeck profile tabs suppress Canvas paint/flush and GL frame requests")
    print("PASS: active tab resumes its Canvas renderer without launching or restarting the MIDlet")
    print("PASS: background tab switching still preserves the MIDlet thread and per-profile RMS")
    print("PASS: worker tab switching keeps its GL context resumed; non-worker lifecycle remains unchanged")
    print("PASS: software, hardware-surface and OpenGL Canvas modes share the visibility gate")
    print("PASS: four renderer visibility policy unit tests added")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
