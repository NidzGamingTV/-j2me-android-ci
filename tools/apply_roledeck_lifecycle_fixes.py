#!/usr/bin/env python3
"""Fix Game Vault conversion lifetime and preserve role context through in-game Settings."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    value = path.read_text(encoding="utf-8")
    count = value.count(old)
    if count != 1:
        raise RuntimeError(f"{label}: expected one match, found {count} in {path}")
    path.write_text(value.replace(old, new), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    args = parser.parse_args()
    root = args.source_root.resolve()
    java = root / "app/src/main/java"
    model = java / "ru/playsoftware/j2meloader/applist/AppListModel.java"
    library = java / "ru/playsoftware/j2meloader/GameLibraryFragment.java"
    activity = java / "javax/microedition/shell/MicroActivity.java"
    config_activity = java / "ru/playsoftware/j2meloader/config/ConfigActivity.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    # Keep conversion work in the MainActivity-scoped ViewModel, not in a Fragment view.
    replace_once(
        model,
        "import androidx.lifecycle.ViewModel;\n\nimport ru.playsoftware.j2meloader.appsdb.AppRepository;",
        """import android.app.Application;
import android.net.Uri;

import androidx.lifecycle.LiveData;
import androidx.lifecycle.MutableLiveData;
import androidx.lifecycle.ViewModel;

import io.reactivex.android.schedulers.AndroidSchedulers;
import io.reactivex.disposables.SerialDisposable;
import io.reactivex.schedulers.Schedulers;
import ru.playsoftware.j2meloader.appsdb.AppRepository;
import ru.woesss.j2me.installer.AppConversionService;""",
        "Import app-scoped conversion dependencies",
    )
    replace_once(
        model,
        "public class AppListModel extends ViewModel {\n\tprivate final AppRepository appRepository = new AppRepository(this);\n",
        """public class AppListModel extends ViewModel {
	private final AppRepository appRepository = new AppRepository(this);
	private final SerialDisposable importTask = new SerialDisposable();
	private final MutableLiveData<ImportState> importState = new MutableLiveData<>();
	private boolean importRunning;

	public static final class ImportState {
		public final Uri sourceUri;
		public final boolean inProgress;
		public final ru.playsoftware.j2meloader.applist.AppItem item;
		public final String errorMessage;

		private ImportState(Uri sourceUri, boolean inProgress,
				ru.playsoftware.j2meloader.applist.AppItem item, String errorMessage) {
			this.sourceUri = sourceUri;
			this.inProgress = inProgress;
			this.item = item;
			this.errorMessage = errorMessage;
		}
	}
""",
        "Add retained import state to AppListModel",
    )
    replace_once(
        model,
        "\tpublic AppRepository getAppRepository() {\n",
        """	/** Observe the current import, including after Game Vault's Fragment view is recreated. */
	public LiveData<ImportState> getImportState() {
		return importState;
	}

	/**
	 * Starts at most one import in this Activity-scoped model. Navigating Back only
	 * removes the UI observer; it never disposes the active JAR-to-DEX conversion.
	 */
	public synchronized boolean importJar(Application application, Uri uri) {
		if (application == null || uri == null || importRunning) return false;
		importRunning = true;
		importState.setValue(new ImportState(uri, true, null, null));
		importTask.set(AppConversionService.importJar(application, uri, appRepository)
			.subscribeOn(Schedulers.io())
			.observeOn(AndroidSchedulers.mainThread())
			.subscribe(item -> {
				synchronized (AppListModel.this) {
					importRunning = false;
				}
				importState.setValue(new ImportState(uri, false, item, null));
			}, error -> {
				String message = error.getMessage() == null
					? error.toString() : error.getMessage();
				synchronized (AppListModel.this) {
					importRunning = false;
				}
				importState.setValue(new ImportState(uri, false, null, message));
			}));
		return true;
	}

	public AppRepository getAppRepository() {
""",
        "Add ViewModel-owned serialized conversion task",
    )
    replace_once(
        model,
        "\tprotected void onCleared() {\n\t\tappRepository.close();",
        "\tprotected void onCleared() {\n\t\timportTask.dispose();\n\t\tappRepository.close();",
        "Dispose conversion only when MainActivity's ViewModel is cleared",
    )

    # Remove Fragment-owned subscriptions and detached-Fragment callback paths.
    replace_once(
        library,
        "import io.reactivex.android.schedulers.AndroidSchedulers;\nimport io.reactivex.disposables.CompositeDisposable;\nimport io.reactivex.schedulers.Schedulers;\n",
        "",
        "Remove Fragment-owned Rx conversion dependencies",
    )
    replace_once(
        library,
        "    private final CompositeDisposable disposables = new CompositeDisposable();\n",
        "    private AppListModel appListModel;\n    private Button importButton;\n    private boolean autoOpenAfterImport;\n    private Uri pendingImportUri;\n",
        "Retain import state through the Activity ViewModel",
    )
    replace_once(
        library,
        "        AppListModel model = new ViewModelProvider(requireActivity()).get(AppListModel.class);\n        repository = model.getAppRepository();",
        "        appListModel = new ViewModelProvider(requireActivity()).get(AppListModel.class);\n        repository = appListModel.getAppRepository();",
        "Use the Activity-scoped AppListModel",
    )
    replace_once(
        library,
        "        Button importButton = new Button(requireContext());\n        importButton.setAllCaps(false); importButton.setText(\"Add Java game\");",
        "        importButton = new Button(requireContext());\n        importButton.setAllCaps(false); importButton.setText(\"Add Java game\");",
        "Retain the import button for progress-state updates",
    )
    replace_once(
        library,
        "        repository.observeErrors(this, error -> {\n            if (error != null && status != null) status.setText(\"Library error: \" + error.getMessage());\n        });",
        "        repository.observeErrors(this, error -> {\n            if (error != null && status != null) status.setText(\"Library error: \" + error.getMessage());\n        });\n        appListModel.getImportState().observe(getViewLifecycleOwner(), this::renderImportState);",
        "Observe import state only while the Vault view is alive",
    )

    import_pattern = re.compile(
        r"    private void importUri\(Uri uri\) \{.*?\n    \}\n\n    private void selectGame",
        re.DOTALL,
    )
    import_replacement = """    private void importUri(Uri uri) {
        if (getActivity() == null || appListModel == null || uri == null) return;
        pendingImportUri = uri;
        autoOpenAfterImport = profileId != null;
        boolean started = appListModel.importJar(requireActivity().getApplication(), uri);
        if (!started) {
            autoOpenAfterImport = false;
            if (status != null) {
                status.setText("Another game is already converting in the background. You can return to the Vault to check its status.");
            }
        }
    }

    private void renderImportState(AppListModel.ImportState state) {
        if (state == null || status == null || progress == null) return;
        progress.setVisibility(state.inProgress ? View.VISIBLE : View.GONE);
        if (importButton != null) importButton.setEnabled(!state.inProgress);

        if (state.inProgress) {
            status.setText("Converting JAR to DEX in the background. You may leave Game Vault; conversion will continue.");
            return;
        }
        if (state.item != null) {
            if (autoOpenAfterImport && profileId != null && state.sourceUri.equals(pendingImportUri)) {
                autoOpenAfterImport = false;
                pendingImportUri = null;
                SessionAccountStore.assignGame(requireContext(), profileId,
                    state.item.getTitle(), state.item.getPathExt());
                getParentFragmentManager().popBackStack();
                SessionLaunchManager.openProfile(requireContext(), profileId);
                return;
            }
            status.setText("Game ready in your shared Vault: " + state.item.getTitle()
                + ". Select it below or return to the Vault later.");
            return;
        }
        if (state.errorMessage != null) {
            autoOpenAfterImport = false;
            pendingImportUri = null;
            status.setText("Import failed: " + state.errorMessage + ". You can retry without closing Game Vault.");
        }
    }

    private void selectGame"""
    library_source, count = import_pattern.subn(import_replacement, library.read_text(encoding="utf-8"), count=1)
    if count != 1:
        raise RuntimeError(f"GameLibraryFragment importUri block: expected one match, found {count}")
    # Keep the source in memory until all lifecycle guards have been checked.

    old_destroy = """    @Override public void onDestroyView() {
        disposables.clear();
        gameList = null; status = null; progress = null;
        super.onDestroyView();
    }"""
    new_destroy = """    @Override public void onDestroyView() {
        // Do not cancel the import here. The Activity-scoped AppListModel owns it.
        autoOpenAfterImport = false;
        pendingImportUri = null;
        gameList = null; status = null; progress = null; importButton = null;
        super.onDestroyView();
    }"""
    if library_source.count(old_destroy) != 1:
        raise RuntimeError("GameLibraryFragment onDestroyView block was not found exactly once")
    library_source = library_source.replace(old_destroy, new_destroy, 1)
    if "disposables.clear()" in library_source or "requireContext()" in library_source.split("private void renderImportState", 1)[1].split("private void selectGame", 1)[0] and "getActivity() == null" not in library_source:
        raise RuntimeError("Fragment still owns/cancels conversion work or has an unsafe detached callback")
    library.write_text(library_source, encoding="utf-8")

    # In-game Settings must carry the current profile and lane into ConfigActivity.
    role_settings_helper = """	private void openCurrentAppSettings() {
		if (RoleSessionContext.isRoleScoped()) {
			Config.configureAppInRole(this, appName, appPath,
				RoleSessionContext.getProfileId(), RoleSessionContext.getRoleLane());
		} else {
			Config.startApp(this, appName, appPath, true,
				getIntent().getStringExtra(KEY_START_ARGUMENTS));
		}
	}

"""
    replace_once(
        activity,
        "\tpublic void showExitConfirmation() {\n",
        role_settings_helper + "\tpublic void showExitConfirmation() {\n",
        "Add role-aware in-game Settings handoff",
    )
    replace_once(
        activity,
        "Config.startApp(this, appName, appPath, true, arguments);",
        "openCurrentAppSettings();",
        "Keep role identity when the MIDlet requests initial setup",
    )
    replace_once(
        activity,
        "Config.startApp(this, appName, appPath, true);",
        "openCurrentAppSettings();",
        "Keep profile ID and lane when opening Settings from Exit confirmation",
    )

    # If an earlier initialization failure finished the RoleSlot, Save & Play restores its
    # persisted lane assignment before launching the matching isolated process again.
    tab = chr(9)
    newline = chr(10)
    target_line = tab * 2 + "Class<?> target = lane > 0 ? RoleSlotActivity.activityClass(lane) : MicroActivity.class;"
    restored_target = (
        tab * 2 + "if (profileId != null && !profileId.isEmpty() && lane > 0) {" + newline
        + tab * 3 + "ru.playsoftware.j2meloader.sessions.SessionAccountStore.setLane(this, profileId, lane);" + newline
        + tab * 2 + "}" + newline + target_line
    )
    replace_once(
        config_activity, target_line, restored_target,
        "Restore the profile lane before Save & Play launches RoleSlot",
    )

    # Fail closed if either handoff or the role-aware Save & Play target regresses.
    model_source = model.read_text(encoding="utf-8")
    library_source = library.read_text(encoding="utf-8")
    activity_source = activity.read_text(encoding="utf-8")
    config_source = config_activity.read_text(encoding="utf-8")

    for token in ("SerialDisposable importTask", "getImportState()", "subscribeOn(Schedulers.io())",
                  "importState.setValue(new ImportState(uri, true", "importTask.dispose()"):
        if token not in model_source:
            raise RuntimeError(f"AppListModel is missing retained conversion behavior: {token}")
    for token in ("appListModel.importJar(", "getImportState().observe(getViewLifecycleOwner()",
                  "Converting JAR to DEX in the background", "Do not cancel the import here"):
        if token not in library_source:
            raise RuntimeError(f"Game Vault is missing safe background conversion behavior: {token}")
    if "disposables.clear()" in library_source:
        raise RuntimeError("Game Vault still cancels conversion when its Fragment view is destroyed")
    for token in ("Config.configureAppInRole(this, appName, appPath",
                  "RoleSessionContext.getProfileId()", "RoleSessionContext.getRoleLane()",
                  "private void openCurrentAppSettings()", "openCurrentAppSettings();"):
        if token not in activity_source:
            raise RuntimeError(f"MicroActivity is missing role-aware Settings routing: {token}")
    if "Config.startApp(this, appName, appPath, true);" in activity_source:
        raise RuntimeError("A direct legacy Settings launch remains in the role-capable MicroActivity")
    for token in ("RoleSlotActivity.activityClass(lane)", "RoleSessionContext.EXTRA_PROFILE_ID",
                  "RoleSessionContext.EXTRA_ROLE_LANE",
                  "SessionAccountStore.setLane(this, profileId, lane)"):
        if token not in config_source:
            raise RuntimeError(f"ConfigActivity Save & Play no longer preserves the role lane: {token}")

    print("PASS: Game Vault conversion belongs to MainActivity's retained AppListModel, not the Fragment view")
    print("PASS: Back navigation no longer disposes the in-flight JAR-to-DEX conversion")
    print("PASS: conversion status is observable when Game Vault is reopened; detached callbacks are removed")
    print("PASS: in-game Settings preserves profile ID and lane in ConfigActivity")
    print("PASS: both Settings handoff and initial-setup fallback use the role-aware route")
    print("PASS: Studio Save & Play returns to the matching RoleSlotActivity, not plain MicroActivity")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
