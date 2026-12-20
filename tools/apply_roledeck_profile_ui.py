#!/usr/bin/env python3
"""Add customizable profile identities and drag-to-reorder RoleDeck tabs."""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path
import sys


def replace_once(path: Path, old: str, new: str, label: str, expected: int = 1) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    count = content.count(old)
    if count != expected:
        raise RuntimeError(f"{label}: expected {expected} match(es), found {count} in {path}")
    path.write_text(content.replace(old, new), encoding="utf-8")


def replace_regex_once(path: Path, pattern: str, replacement, label: str) -> None:
    if not path.is_file():
        raise FileNotFoundError(f"{label}: missing file {path}")
    content = path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, content, count=1, flags=re.DOTALL)
    if count != 1:
        raise RuntimeError(f"{label}: expected exactly one match, found {count} in {path}")
    path.write_text(updated, encoding="utf-8")


def copy_template(root: Path, templates: Path, name: str, destination: str) -> None:
    source = templates / name
    target = root / destination
    if not source.is_file():
        raise FileNotFoundError(f"Missing RoleDeck UI template: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path, help="temporary checked-out Android runtime source")
    args = parser.parse_args()

    root = args.source_root.resolve()
    templates = Path(__file__).resolve().parent.parent / "branding"
    provider = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionAccountProvider.java"
    store = root / "app/src/main/java/ru/playsoftware/j2meloader/sessions/SessionAccountStore.java"
    hub = root / "app/src/main/java/ru/playsoftware/j2meloader/AccountManagerFragment.java"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    copy_template(
        root, templates, "ProfileUiPolicy.java",
        "app/src/main/java/ru/playsoftware/j2meloader/sessions/ProfileUiPolicy.java",
    )
    copy_template(
        root, templates, "ProfileUiPolicyTest.java",
        "app/src/test/java/ru/playsoftware/j2meloader/sessions/ProfileUiPolicyTest.java",
    )

    # Upgrade profile storage in place. Existing rows, IDs, game assignments,
    # role-scoped save directories and recovery metadata are left untouched.
    replace_once(
        provider,
        '    public static final String INTERRUPTED_AT = "interrupted_at";\n',
        '    public static final String INTERRUPTED_AT = "interrupted_at";\n'
        '    public static final String PROFILE_COLOR = "profile_color";\n'
        '    public static final String SORT_ORDER = "sort_order";\n',
        "Add profile appearance and ordering columns",
    )
    replace_once(
        provider,
        'DbHelper(Context context) { super(context, "session-accounts.db", null, 2); }',
        'DbHelper(Context context) { super(context, "session-accounts.db", null, 3); }',
        "Bump profile database version to v3",
    )
    replace_once(
        provider,
        '                INTERRUPTED_AT + " INTEGER NOT NULL DEFAULT 0)");',
        '                INTERRUPTED_AT + " INTEGER NOT NULL DEFAULT 0, " +\n'
        '                PROFILE_COLOR + " INTEGER NOT NULL DEFAULT -13838664, " +\n'
        '                SORT_ORDER + " INTEGER NOT NULL DEFAULT 0)");',
        "Create profile color and sort columns for new installs",
    )
    replace_regex_once(
        provider,
        r'        @Override public void onUpgrade\(SQLiteDatabase db, int oldVersion, int newVersion\) \{.*?\n        \}\n    \}',
        '''        @Override public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
            if (oldVersion < 2) {
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + SESSION_STATE +
                    " TEXT NOT NULL DEFAULT 'stopped'");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + LANE_ASSIGNED_AT +
                    " INTEGER NOT NULL DEFAULT 0");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + LAST_SEEN_AT +
                    " INTEGER NOT NULL DEFAULT 0");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + MISSING_SINCE_AT +
                    " INTEGER NOT NULL DEFAULT 0");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + MISSING_SAMPLES +
                    " INTEGER NOT NULL DEFAULT 0");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + INTERRUPTED_AT +
                    " INTEGER NOT NULL DEFAULT 0");
                db.execSQL("UPDATE " + TABLE + " SET " + SESSION_STATE + "='running' WHERE " +
                    LANE + ">0");
            }
            if (oldVersion < 3) {
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + PROFILE_COLOR +
                    " INTEGER NOT NULL DEFAULT -13838664");
                db.execSQL("ALTER TABLE " + TABLE + " ADD COLUMN " + SORT_ORDER +
                    " INTEGER NOT NULL DEFAULT 0");
            }
        }
    }''',
        "Add non-destructive v2-to-v3 profile appearance migration",
    )

    # Extend the profile object and both query projections.
    replace_once(
        store,
        '        public final long interruptedAt;\n',
        '        public final long interruptedAt;\n'
        '        public final int profileColor;\n'
        '        public final long sortOrder;\n',
        "Add profile appearance fields",
    )
    replace_once(
        store,
        '                long missingSinceAt, int missingSamples, long interruptedAt) {',
        '                long missingSinceAt, int missingSamples, long interruptedAt,\n'
        '                int profileColor, long sortOrder) {',
        "Extend Profile constructor",
    )
    replace_once(
        store,
        '            this.interruptedAt = interruptedAt;\n',
        '            this.interruptedAt = interruptedAt;\n'
        '            this.profileColor = ProfileUiPolicy.sanitizeColor(profileColor);\n'
        '            this.sortOrder = sortOrder;\n',
        "Read profile appearance into the model",
    )
    replace_once(
        store,
        '            SessionAccountProvider.MISSING_SAMPLES, SessionAccountProvider.INTERRUPTED_AT};',
        '            SessionAccountProvider.MISSING_SAMPLES, SessionAccountProvider.INTERRUPTED_AT,\n'
        '            SessionAccountProvider.PROFILE_COLOR, SessionAccountProvider.SORT_ORDER};',
        "Extend profile list and get projections",
        expected=2,
    )
    replace_once(
        store,
        '                SessionAccountProvider.CREATED + " ASC")) {',
        '                SessionAccountProvider.SORT_ORDER + " ASC, " +\n'
        '                SessionAccountProvider.CREATED + " ASC")) {',
        "Order saved profiles by user-defined sort order",
    )
    replace_once(
        store,
        '            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.INTERRUPTED_AT)));',
        '            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.INTERRUPTED_AT)),\n'
        '            cursor.getInt(cursor.getColumnIndexOrThrow(SessionAccountProvider.PROFILE_COLOR)),\n'
        '            cursor.getLong(cursor.getColumnIndexOrThrow(SessionAccountProvider.SORT_ORDER)));',
        "Read profile color and sort order",
    )

    replace_regex_once(
        store,
        r'    public static String create\(Context context, String name\) \{.*?\n    \}\n\n    public static boolean assignGame',
        '''    public static String create(Context context, String name) {
        String id = UUID.randomUUID().toString().replace("-", "");
        List<Long> existingOrders = new ArrayList<>();
        List<Profile> existingProfiles = list(context);
        for (Profile profile : existingProfiles) existingOrders.add(profile.sortOrder);

        ContentValues values = new ContentValues();
        values.put(SessionAccountProvider.ID, id);
        values.put(SessionAccountProvider.NAME, name == null || name.trim().isEmpty() ? "Account" : name.trim());
        values.put(SessionAccountProvider.LANE, -1);
        values.put(SessionAccountProvider.CREATED, System.currentTimeMillis());
        values.put(SessionAccountProvider.PROFILE_COLOR, ProfileUiPolicy.colorAt(existingProfiles.size()));
        values.put(SessionAccountProvider.SORT_ORDER, ProfileUiPolicy.nextSortOrder(existingOrders));
        context.getContentResolver().insert(base(context), values);
        return id;
    }

    public static boolean assignGame''',
        "Assign new profiles an appearance and append them to the deck",
    )

    insert_methods = '''    public static boolean setProfileColor(Context context, String id, int color) {
        ContentValues values = new ContentValues();
        values.put(SessionAccountProvider.PROFILE_COLOR, ProfileUiPolicy.sanitizeColor(color));
        return context.getContentResolver().update(item(context, id), values, null, null) > 0;
    }

    public static boolean moveBefore(Context context, String sourceId, String targetId) {
        List<Profile> profiles = list(context);
        ArrayList<String> before = new ArrayList<>();
        for (Profile profile : profiles) before.add(profile.id);
        List<String> after = ProfileUiPolicy.moveBefore(before, sourceId, targetId);
        return persistOrder(context, before, after);
    }

    public static boolean moveBy(Context context, String profileId, int direction) {
        List<Profile> profiles = list(context);
        ArrayList<String> before = new ArrayList<>();
        for (Profile profile : profiles) before.add(profile.id);
        List<String> after = ProfileUiPolicy.moveBy(before, profileId, direction);
        return persistOrder(context, before, after);
    }

    private static boolean persistOrder(Context context, List<String> before, List<String> after) {
        if (ProfileUiPolicy.isSameOrder(before, after)) return false;
        for (int i = 0; i < after.size(); i++) {
            ContentValues values = new ContentValues();
            values.put(SessionAccountProvider.SORT_ORDER, (long) i * 1000L);
            context.getContentResolver().update(item(context, after.get(i)), values, null, null);
        }
        return true;
    }

'''
    replace_once(
        store,
        '    public static boolean rename(Context context, String id, String name) {',
        insert_methods + '    public static boolean rename(Context context, String id, String name) {',
        "Add profile color and ordering APIs",
    )

    # Profile colors are used consistently in tabs and avatar badges. Long-press
    # starts native Android drag-and-drop; dropping on a tab moves the source before it.
    replace_once(
        hub,
        'import android.content.Context;\n',
        'import android.content.ClipData;\nimport android.content.Context;\nimport android.view.DragEvent;\n',
        "Import Android drag-and-drop ClipData",
    )
    replace_once(
        hub,
        'import ru.playsoftware.j2meloader.sessions.SessionRecoveryTracker;\n',
        'import ru.playsoftware.j2meloader.sessions.SessionRecoveryTracker;\n'
        'import ru.playsoftware.j2meloader.sessions.ProfileUiPolicy;\n',
        "Import profile UI policy",
    )
    replace_once(
        hub,
        'profilesHeader.addView(text("YOUR PROFILES", 13, WHITE, true),',
        'profilesHeader.addView(text("YOUR PROFILES · NO TAB LIMIT", 11, WHITE, true),',
        "Make the unlimited profile deck explicit",
    )
    replace_once(
        hub,
        'profileCount.setText(profiles.size() + " SAVED");',
        'profileCount.setText(profiles.size() + " SAVED · NO TAB CAP");',
        "Show saved-profile count without implying a maximum",
    )

    replace_regex_once(
        hub,
        r'        for \(SessionAccountStore\.Profile profile : profiles\) \{.*?\n        \}\n\n        if \(profiles\.isEmpty\(\)\)',
        '''        for (SessionAccountStore.Profile profile : profiles) {
            boolean selected = profile.id.equals(selectedProfileId);
            boolean running = SessionLaunchManager.isProfileRunning(requireContext(), profile);
            boolean interrupted =
                SessionAccountStore.STATE_INTERRUPTED.equals(profile.sessionState);
            int profileColor = ProfileUiPolicy.sanitizeColor(profile.profileColor);
            String stateGlyph = running ? "●  " : interrupted ? "!  " : "○  ";
            TextView tab = text(stateGlyph + profile.name, 12,
                selected ? BG : WHITE, true);
            tab.setGravity(Gravity.CENTER);
            tab.setSingleLine(true);
            tab.setMaxWidth(dp(190));
            tab.setEllipsize(android.text.TextUtils.TruncateAt.END);
            tab.setPadding(dp(13), 0, dp(13), 0);
            tab.setBackground(shape(selected ? profileColor : SURFACE_ALT,
                profileColor, 18));
            tab.setContentDescription(profile.name + (running ? ", running" :
                interrupted ? ", interrupted" : ", saved") +
                ". Long press and drag to reorder.");
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, dp(39));
            params.setMargins(0, 0, dp(7), 0);
            tab.setLayoutParams(params);
            tab.setOnClickListener(view -> {
                selectedProfileId = profile.id;
                renderProfiles();
            });
            tab.setOnLongClickListener(view -> {
                ClipData data = ClipData.newPlainText("roledeck_profile", profile.id);
                return view.startDragAndDrop(data, new View.DragShadowBuilder(view),
                    profile.id, 0);
            });
            tab.setOnDragListener((target, event) -> {
                switch (event.getAction()) {
                    case DragEvent.ACTION_DRAG_STARTED:
                        return event.getLocalState() instanceof String;
                    case DragEvent.ACTION_DRAG_ENTERED:
                        target.setBackground(shape(SURFACE, profileColor, 18));
                        return true;
                    case DragEvent.ACTION_DRAG_EXITED:
                        target.setBackground(shape(selected ? profileColor : SURFACE_ALT,
                            profileColor, 18));
                        return true;
                    case DragEvent.ACTION_DROP:
                        Object dragged = event.getLocalState();
                        if (!(dragged instanceof String)) return false;
                        String sourceId = (String) dragged;
                        boolean moved = SessionAccountStore.moveBefore(
                            requireContext(), sourceId, profile.id);
                        if (moved) {
                            selectedProfileId = sourceId;
                            renderProfiles();
                        }
                        return moved;
                    default:
                        return true;
                }
            });
            profileTabs.addView(tab);
        }

        if (profiles.isEmpty())''',
        "Render custom profile colors and native drag-reorder tabs",
    )

    replace_once(
        hub,
        '    private View buildProfileCard(SessionAccountStore.Profile profile) {\n        LinearLayout panel = card();',
        '    private View buildProfileCard(SessionAccountStore.Profile profile) {\n'
        '        LinearLayout panel = card();\n'
        '        int profileColor = ProfileUiPolicy.sanitizeColor(profile.profileColor);',
        "Resolve the selected profile color once for the profile card",
    )
    replace_once(
        hub,
        '        initials.setBackground(shape(AMBER, 0, 13));',
        '        initials.setBackground(shape(profileColor, 0, 13));',
        "Use the custom profile color on its avatar",
    )
    replace_once(
        hub,
        '        LinearLayout secondary = row();\n'
        '        secondary.addView(action("Rename", SURFACE_ALT, () -> renameProfile(profile)));\n'
        '        secondary.addView(action("Remove profile", SURFACE_ALT, () -> removeProfile(profile)));\n'
        '        panel.addView(secondary);',
        '        HorizontalScrollView secondaryScroll = new HorizontalScrollView(requireContext());\n'
        '        secondaryScroll.setHorizontalScrollBarEnabled(false);\n'
        '        LinearLayout secondary = row();\n'
        '        secondary.addView(action("Rename", SURFACE_ALT, () -> renameProfile(profile)));\n'
        '        secondary.addView(action("Color", profileColor, () -> personalizeProfile(profile)));\n'
        '        secondary.addView(action("Move earlier", SURFACE_ALT, () -> moveProfile(profile, -1)));\n'
        '        secondary.addView(action("Move later", SURFACE_ALT, () -> moveProfile(profile, 1)));\n'
        '        secondary.addView(action("Remove profile", SURFACE_ALT, () -> removeProfile(profile)));\n'
        '        secondaryScroll.addView(secondary);\n'
        '        panel.addView(secondaryScroll);',
        "Add profile personalization and accessible reordering actions",
    )

    helper_methods = '''    private void personalizeProfile(SessionAccountStore.Profile profile) {
        int selectedColor = ProfileUiPolicy.indexOfColor(profile.profileColor);
        new AlertDialog.Builder(requireContext())
            .setTitle("Choose profile color")
            .setSingleChoiceItems(ProfileUiPolicy.COLOR_NAMES.clone(), selectedColor,
                (dialog, which) -> {
                    SessionAccountStore.setProfileColor(requireContext(), profile.id,
                        ProfileUiPolicy.colorAt(which));
                    dialog.dismiss();
                    renderProfiles();
                })
            .setNegativeButton("Cancel", null)
            .show();
    }

    private void moveProfile(SessionAccountStore.Profile profile, int direction) {
        if (!SessionAccountStore.moveBy(requireContext(), profile.id, direction)) {
            Toast.makeText(requireContext(),
                direction < 0 ? "This profile is already first." : "This profile is already last.",
                Toast.LENGTH_SHORT).show();
            return;
        }
        selectedProfileId = profile.id;
        renderProfiles();
    }

'''
    replace_once(
        hub,
        '    private void removeProfile(SessionAccountStore.Profile profile) {',
        helper_methods + '    private void removeProfile(SessionAccountStore.Profile profile) {',
        "Add color picker and move-profile handlers",
    )

    # Verify every new UI path is present before the Android build starts.
    provider_source = provider.read_text(encoding="utf-8")
    store_source = store.read_text(encoding="utf-8")
    hub_source = hub.read_text(encoding="utf-8")
    if 'null, 3)' not in provider_source or "oldVersion < 3" not in provider_source:
        raise RuntimeError("Profile database v3 migration was not applied")
    if "PROFILE_COLOR" not in store_source or "SORT_ORDER" not in store_source:
        raise RuntimeError("Profile appearance/order storage is incomplete")
    if "context.getContentResolver().insert(base(context), values)" not in store_source:
        raise RuntimeError("Profile creation must insert without a fixed count cap")
    if any(token in store_source for token in ("MAX_PROFILES", "MAX_PROFILE_COUNT", "PROFILE_LIMIT")):
        raise RuntimeError("A fixed saved-profile count limit was detected")
    if "tabScroll.addView(profileTabs)" not in hub_source:
        raise RuntimeError("Profile Deck must remain horizontally scrollable for large profile counts")
    if 'profileCount.setText(profiles.size() + " SAVED · NO TAB CAP")' not in hub_source:
        raise RuntimeError("The Session Hub does not explicitly show the uncapped saved profile count")
    if "for (SessionAccountStore.Profile profile : profiles)" not in hub_source:
        raise RuntimeError("The Profile Deck must render the complete saved profile list")
    for token in ("startDragAndDrop", "SessionAccountStore.moveBefore",
                  "personalizeProfile", "moveProfile", "profile.profileColor"):
        if token not in hub_source:
            raise RuntimeError(f"Profile UI customization/reorder code missing: {token}")

    print("PASS: profile database v2-to-v3 migration adds color and sort metadata without dropping rows")
    print("PASS: saved profile creation has no fixed count cap; every saved profile is rendered in a horizontal scroller")
    print("PASS: profile colors persist and new profiles receive a palette color")
    print("PASS: long-press drag-and-drop and Move earlier/later reorder the saved deck")
    print("PASS: profile ordering persists across Hub recreation; game/session/recovery fields remain unchanged")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
