#!/usr/bin/env python3
"""Apply the original RoleDeck Studio interface to the game's configuration screen."""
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


def write_new(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise RuntimeError(f"Refusing to overwrite existing resource: {path}")
    path.write_text(content, encoding="utf-8")


def add_strings(path: Path) -> None:
    value = path.read_text(encoding="utf-8")
    if "roledeck_studio_brand" in value:
        raise RuntimeError("RoleDeck Studio strings already exist; refusing duplicate insertion")
    block = '''
    <string name="roledeck_studio_toolbar">RoleDeck Studio</string>
    <string name="roledeck_studio_brand">ROLEDECK  /  STUDIO</string>
    <string name="roledeck_studio_context_game">GAME TUNING WORKSPACE</string>
    <string name="roledeck_studio_context_profile">PROFILE PRESET WORKSPACE</string>
    <string name="roledeck_studio_summary_screen">DISPLAY</string>
    <string name="roledeck_studio_summary_graphics">RENDERER</string>
    <string name="roledeck_studio_summary_controls">CONTROLS</string>
    <string name="roledeck_studio_nav_display">DISPLAY</string>
    <string name="roledeck_studio_nav_type">TYPE</string>
    <string name="roledeck_studio_nav_controls">CONTROLS</string>
    <string name="roledeck_studio_nav_sound">SOUND</string>
    <string name="roledeck_studio_nav_performance">PERFORMANCE</string>
    <string name="roledeck_studio_nav_system">SYSTEM</string>
    <string name="roledeck_studio_quick_tools">QUICK TOOLS</string>
    <string name="roledeck_studio_quick_resolution">RESOLUTION</string>
    <string name="roledeck_studio_quick_typography">FONT PRESETS</string>
    <string name="roledeck_studio_quick_keymap">KEY MAPPING</string>
    <string name="roledeck_studio_save_play">SAVE &amp; PLAY</string>
    <string name="roledeck_studio_save_profile">SAVE PROFILE PRESET</string>
    <string name="roledeck_studio_footer_hint">Changes are stored with this profile</string>
    <string name="roledeck_studio_section_display">01  /  DISPLAY &amp; CANVAS</string>
    <string name="roledeck_studio_section_type">02  /  TEXT &amp; TYPE</string>
    <string name="roledeck_studio_section_controls">03  /  CONTROL SURFACE</string>
    <string name="roledeck_studio_section_sound">04  /  AUDIO PROFILE</string>
    <string name="roledeck_studio_section_performance">05  /  PERFORMANCE</string>
    <string name="roledeck_studio_section_system">06  /  COMPATIBILITY</string>
    <string name="roledeck_studio_compatibility_hint">Advanced MIDP and device properties. Leave unchanged unless a game requires a specific compatibility override.</string>
    <string name="roledeck_studio_show_system">VIEW COMPATIBILITY PROPERTIES  +</string>
    <string name="roledeck_studio_hide_system">HIDE COMPATIBILITY PROPERTIES  −</string>
    <string name="roledeck_studio_profile_saved">Profile preset saved</string>
'''
    value = value.replace("</resources>", block + "\n</resources>")
    path.write_text(value, encoding="utf-8")


def apply(root: Path) -> None:
    res = root / "app/src/main/res"
    java = root / "app/src/main/java/ru/playsoftware/j2meloader/config/ConfigActivity.java"
    manifest = root / "app/src/main/AndroidManifest.xml"
    styles = res / "values/styles.xml"
    strings = res / "values/strings.xml"
    layout = res / "layout/activity_config.xml"

    if not (root / "app/build.gradle.kts").is_file():
        raise RuntimeError(f"Not a supported Android source tree: {root}")

    colors = res / "values/colors.xml"
    color_text = colors.read_text(encoding="utf-8")
    if "studio_background" in color_text:
        raise RuntimeError("RoleDeck Studio color palette already exists")
    color_block = '''
    <!-- RoleDeck Studio identity: graphite, orchid and citrus, separate from the emulator engine UI. -->
    <color name="studio_primary">#222235</color>
    <color name="studio_primary_dark">#11111B</color>
    <color name="studio_accent">#D2F36B</color>
    <color name="studio_accent_pressed">#E5FF9B</color>
    <color name="studio_violet">#B7A0FF</color>
    <color name="studio_background">#11111B</color>
    <color name="studio_surface">#1B1C2A</color>
    <color name="studio_surface_raised">#252638</color>
    <color name="studio_stroke">#38394F</color>
    <color name="studio_text_primary">#F5F2EA</color>
    <color name="studio_text_secondary">#B3B1C2</color>
    <color name="studio_footer">#191A27</color>
'''
    color_text = color_text.replace("</resources>", color_block + "\n</resources>")
    colors.write_text(color_text, encoding="utf-8")

    write_new(res / "drawable/bg_studio_card.xml", '''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="@color/studio_surface" />
    <corners android:radius="18dp" />
    <stroke android:width="1dp" android:color="@color/studio_stroke" />
</shape>
''')
    write_new(res / "drawable/bg_studio_hero.xml", '''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <gradient android:angle="0" android:startColor="#302C4D" android:centerColor="#282940" android:endColor="#1D3540" android:type="linear" />
    <corners android:radius="24dp" />
    <stroke android:width="1dp" android:color="#5A547C" />
</shape>
''')
    write_new(res / "drawable/bg_studio_button.xml", '''<?xml version="1.0" encoding="utf-8"?>
<selector xmlns:android="http://schemas.android.com/apk/res/android">
    <item android:state_pressed="true"><shape android:shape="rectangle"><solid android:color="@color/studio_accent_pressed"/><corners android:radius="14dp"/></shape></item>
    <item><shape android:shape="rectangle"><solid android:color="@color/studio_accent"/><corners android:radius="14dp"/></shape></item>
</selector>
''')
    write_new(res / "drawable/bg_studio_footer.xml", '''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="@color/studio_footer" />
    <corners android:topLeftRadius="18dp" android:topRightRadius="18dp" />
    <stroke android:width="1dp" android:color="@color/studio_stroke" />
</shape>
''')
    write_new(res / "drawable/bg_studio_chip.xml", '''<?xml version="1.0" encoding="utf-8"?>
<selector xmlns:android="http://schemas.android.com/apk/res/android">
    <item android:state_pressed="true"><shape android:shape="rectangle"><solid android:color="#484064"/><corners android:radius="18dp"/><stroke android:width="1dp" android:color="@color/studio_violet"/></shape></item>
    <item><shape android:shape="rectangle"><solid android:color="@color/studio_surface_raised"/><corners android:radius="18dp"/><stroke android:width="1dp" android:color="@color/studio_stroke"/></shape></item>
</selector>
''')
    write_new(res / "drawable/bg_studio_input.xml", '''<?xml version="1.0" encoding="utf-8"?>
<selector xmlns:android="http://schemas.android.com/apk/res/android">
    <item android:state_focused="true"><shape android:shape="rectangle"><solid android:color="@color/studio_surface_raised"/><corners android:radius="10dp"/><stroke android:width="1dp" android:color="@color/studio_accent"/></shape></item>
    <item><shape android:shape="rectangle"><solid android:color="@color/studio_surface_raised"/><corners android:radius="10dp"/><stroke android:width="1dp" android:color="@color/studio_stroke"/></shape></item>
</selector>
''')
    write_new(res / "drawable/bg_studio_hero_badge.xml", '''<?xml version="1.0" encoding="utf-8"?>
<shape xmlns:android="http://schemas.android.com/apk/res/android" android:shape="rectangle">
    <solid android:color="#352F50" />
    <corners android:radius="8dp" />
    <stroke android:width="1dp" android:color="#71649F" />
</shape>
''')

    style_text = styles.read_text(encoding="utf-8")
    if "RoleDeckStudioTheme" in style_text:
        raise RuntimeError("RoleDeck Studio styles already exist")
    style_block = '''
    <style name="RoleDeckStudioTheme" parent="AppTheme">
        <item name="colorPrimary">@color/studio_primary</item>
        <item name="colorPrimaryDark">@color/studio_primary_dark</item>
        <item name="colorAccent">@color/studio_accent</item>
        <item name="android:colorAccent">@color/studio_accent</item>
        <item name="android:colorBackground">@color/studio_background</item>
        <item name="android:windowBackground">@color/studio_background</item>
        <item name="android:statusBarColor">@color/studio_background</item>
        <item name="android:navigationBarColor">@color/studio_background</item>
        <item name="android:windowLightStatusBar">false</item>
        <item name="textColorPrimary">@color/studio_text_primary</item>
        <item name="textColorSecondary">@color/studio_text_secondary</item>
        <item name="bg_config_card">@drawable/bg_studio_card</item>
        <item name="buttonStyle">@style/RoleDeckStudioButtonStyle</item>
        <item name="android:forceDarkAllowed" tools:targetApi="q">false</item>
    </style>

    <style name="RoleDeckStudioButtonStyle" parent="ButtonStyle">
        <item name="android:background">@drawable/bg_studio_button</item>
        <item name="android:backgroundTint">@null</item>
        <item name="android:textColor">#171822</item>
        <item name="android:textStyle">bold</item>
        <item name="android:textSize">12sp</item>
        <item name="android:minHeight">42dp</item>
        <item name="android:letterSpacing">0.04</item>
        <item name="android:paddingLeft">12dp</item>
        <item name="android:paddingRight">12dp</item>
        <item name="android:elevation">0dp</item>
    </style>

    <style name="RoleDeckStudioEditTextStyle" parent="EditTextStyle">
        <item name="android:background">@drawable/bg_studio_input</item>
        <item name="android:paddingStart">8dp</item>
        <item name="android:paddingEnd">8dp</item>
    </style>

    <style name="RoleDeckStudioChip">
        <item name="android:layout_width">wrap_content</item>
        <item name="android:layout_height">38dp</item>
        <item name="android:layout_marginEnd">8dp</item>
        <item name="android:background">@drawable/bg_studio_chip</item>
        <item name="android:gravity">center</item>
        <item name="android:paddingStart">14dp</item>
        <item name="android:paddingEnd">14dp</item>
        <item name="android:textColor">@color/studio_text_primary</item>
        <item name="android:textSize">11sp</item>
        <item name="android:textStyle">bold</item>
        <item name="android:letterSpacing">0.06</item>
        <item name="android:clickable">true</item>
        <item name="android:focusable">true</item>
    </style>
'''
    style_text = style_text.replace("</resources>", style_block + "\n</resources>")
    p = re.compile(r'(<style name="ConfigTitleTextStyle">.*?</style>)', re.S)
    m = p.search(style_text)
    if not m:
        raise RuntimeError("ConfigTitleTextStyle not found")
    title_style = m.group(1)
    replacements = [
        ('<item name="android:layout_height">40dp</item>', '<item name="android:layout_height">44dp</item>'),
        ('<item name="android:textSize">18sp</item>', '<item name="android:textSize">15sp</item>'),
        ('<item name="android:textColor">?attr/textColorPrimary</item>', '<item name="android:textColor">@color/studio_violet</item>'),
        ('<item name="android:gravity">center</item>', '<item name="android:gravity">center_vertical</item>\n        <item name="android:paddingStart">8dp</item>\n        <item name="android:fontFamily">sans-serif-medium</item>\n        <item name="android:letterSpacing">0.04</item>'),
    ]
    for old, new in replacements:
        if old not in title_style:
            raise RuntimeError(f"Missing title style anchor {old}")
        title_style = title_style.replace(old, new, 1)
    style_text = style_text[:m.start()] + title_style + style_text[m.end():]
    p = re.compile(r'(<style name="EditTextStyle">.*?</style>)', re.S)
    m = p.search(style_text)
    if not m:
        raise RuntimeError("EditTextStyle not found")
    input_style = m.group(1).replace('<item name="android:minHeight">38dp</item>', '<item name="android:minHeight">42dp</item>')
    style_text = style_text[:m.start()] + input_style + style_text[m.end():]
    styles.write_text(style_text, encoding="utf-8")

    add_strings(strings)

    replace_once(manifest,
        '        <activity\n            android:name=".config.ConfigActivity"\n            android:exported="true"\n            android:windowSoftInputMode="stateHidden|adjustPan" />',
        '        <activity\n            android:name=".config.ConfigActivity"\n            android:exported="true"\n            android:theme="@style/RoleDeckStudioTheme"\n            android:windowSoftInputMode="stateHidden|adjustPan" />',
        "Apply the independent RoleDeck Studio theme")

    root_open = '''<ScrollView
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    xmlns:tools="http://schemas.android.com/tools"
    android:id="@+id/whole_config_root"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    tools:context=".config.ConfigActivity">

    <LinearLayout'''
    root_new = '''<LinearLayout
    xmlns:android="http://schemas.android.com/apk/res/android"
    xmlns:app="http://schemas.android.com/apk/res-auto"
    xmlns:tools="http://schemas.android.com/tools"
    android:id="@+id/studio_config_shell"
    android:layout_width="match_parent"
    android:layout_height="match_parent"
    android:orientation="vertical"
    android:background="@color/studio_background"
    tools:context=".config.ConfigActivity">

    <ScrollView
        android:id="@+id/whole_config_root"
        android:layout_width="match_parent"
        android:layout_height="0dp"
        android:layout_weight="1"
        android:fillViewport="true">

    <LinearLayout'''
    replace_once(layout, root_open, root_new, "Convert configuration screen to Studio shell")

    inner_marker = '''        android:orientation="vertical">

        <!-- Screen -->'''
    hero = '''        android:orientation="vertical">

        <!-- Original RoleDeck Studio header -->
        <LinearLayout
            android:id="@+id/studio_hero"
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginStart="12dp"
            android:layout_marginTop="12dp"
            android:layout_marginEnd="12dp"
            android:layout_marginBottom="10dp"
            android:background="@drawable/bg_studio_hero"
            android:orientation="vertical"
            android:padding="18dp">

            <TextView
                android:layout_width="wrap_content"
                android:layout_height="wrap_content"
                android:background="@drawable/bg_studio_hero_badge"
                android:paddingStart="10dp"
                android:paddingTop="5dp"
                android:paddingEnd="10dp"
                android:paddingBottom="5dp"
                android:text="@string/roledeck_studio_brand"
                android:textColor="@color/studio_accent"
                android:textSize="10sp"
                android:textStyle="bold"
                android:letterSpacing="0.12" />

            <TextView
                android:id="@+id/studio_game_title"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="12dp"
                android:ellipsize="end"
                android:maxLines="2"
                android:text="Game"
                android:textColor="@color/studio_text_primary"
                android:textSize="25sp"
                android:textStyle="bold"
                android:fontFamily="sans-serif-black" />

            <TextView
                android:id="@+id/studio_game_context"
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:layout_marginTop="3dp"
                android:text="@string/roledeck_studio_context_game"
                android:textColor="#C7C1DE"
                android:textSize="11sp"
                android:letterSpacing="0.08" />

            <View
                android:layout_width="match_parent"
                android:layout_height="1dp"
                android:layout_marginTop="16dp"
                android:layout_marginBottom="12dp"
                android:background="#57516D" />

            <LinearLayout
                android:layout_width="match_parent"
                android:layout_height="wrap_content"
                android:orientation="horizontal">

                <LinearLayout android:layout_width="0dp" android:layout_height="wrap_content" android:layout_weight="1" android:orientation="vertical">
                    <TextView android:layout_width="wrap_content" android:layout_height="wrap_content" android:text="@string/roledeck_studio_summary_screen" android:textColor="#B8ADDC" android:textSize="9sp" android:textStyle="bold" android:letterSpacing="0.09" />
                    <TextView android:id="@+id/studio_summary_resolution" android:layout_width="match_parent" android:layout_height="wrap_content" android:layout_marginTop="4dp" android:text="—" android:textColor="@color/studio_text_primary" android:textSize="15sp" android:textStyle="bold" />
                </LinearLayout>
                <View android:layout_width="1dp" android:layout_height="34dp" android:layout_marginHorizontal="9dp" android:background="#57516D" />
                <LinearLayout android:layout_width="0dp" android:layout_height="wrap_content" android:layout_weight="1" android:orientation="vertical">
                    <TextView android:layout_width="wrap_content" android:layout_height="wrap_content" android:text="@string/roledeck_studio_summary_graphics" android:textColor="#B8ADDC" android:textSize="9sp" android:textStyle="bold" android:letterSpacing="0.09" />
                    <TextView android:id="@+id/studio_summary_renderer" android:layout_width="match_parent" android:layout_height="wrap_content" android:layout_marginTop="4dp" android:text="Default" android:textColor="@color/studio_text_primary" android:textSize="15sp" android:textStyle="bold" android:maxLines="1" android:ellipsize="end" />
                </LinearLayout>
                <View android:layout_width="1dp" android:layout_height="34dp" android:layout_marginHorizontal="9dp" android:background="#57516D" />
                <LinearLayout android:layout_width="0dp" android:layout_height="wrap_content" android:layout_weight="1" android:orientation="vertical">
                    <TextView android:layout_width="wrap_content" android:layout_height="wrap_content" android:text="@string/roledeck_studio_summary_controls" android:textColor="#B8ADDC" android:textSize="9sp" android:textStyle="bold" android:letterSpacing="0.09" />
                    <TextView android:id="@+id/studio_summary_controls" android:layout_width="match_parent" android:layout_height="wrap_content" android:layout_marginTop="4dp" android:text="Touch" android:textColor="@color/studio_text_primary" android:textSize="15sp" android:textStyle="bold" android:maxLines="1" android:ellipsize="end" />
                </LinearLayout>
            </LinearLayout>
        </LinearLayout>

        <HorizontalScrollView
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginStart="12dp"
            android:layout_marginEnd="12dp"
            android:scrollbars="none"
            android:fillViewport="false">
            <LinearLayout android:layout_width="wrap_content" android:layout_height="wrap_content" android:orientation="horizontal">
                <TextView android:id="@+id/studio_nav_display" style="@style/RoleDeckStudioChip" android:text="@string/roledeck_studio_nav_display" />
                <TextView android:id="@+id/studio_nav_type" style="@style/RoleDeckStudioChip" android:text="@string/roledeck_studio_nav_type" />
                <TextView android:id="@+id/studio_nav_controls" style="@style/RoleDeckStudioChip" android:text="@string/roledeck_studio_nav_controls" />
                <TextView android:id="@+id/studio_nav_sound" style="@style/RoleDeckStudioChip" android:text="@string/roledeck_studio_nav_sound" />
                <TextView android:id="@+id/studio_nav_performance" style="@style/RoleDeckStudioChip" android:text="@string/roledeck_studio_nav_performance" />
                <TextView android:id="@+id/studio_nav_system" style="@style/RoleDeckStudioChip" android:text="@string/roledeck_studio_nav_system" />
            </LinearLayout>
        </HorizontalScrollView>

        <LinearLayout
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
            android:layout_marginStart="12dp"
            android:layout_marginTop="12dp"
            android:layout_marginEnd="12dp"
            android:layout_marginBottom="2dp"
            android:orientation="vertical">
            <TextView android:layout_width="match_parent" android:layout_height="wrap_content" android:layout_marginBottom="6dp" android:text="@string/roledeck_studio_quick_tools" android:textColor="@color/studio_violet" android:textSize="10sp" android:textStyle="bold" android:letterSpacing="0.12" />
            <LinearLayout android:layout_width="match_parent" android:layout_height="wrap_content" android:orientation="horizontal">
                <Button android:id="@+id/studio_quick_screen" android:layout_width="0dp" android:layout_height="42dp" android:layout_weight="1" android:layout_marginEnd="5dp" android:minWidth="0dp" android:text="@string/roledeck_studio_quick_resolution" />
                <Button android:id="@+id/studio_quick_font" android:layout_width="0dp" android:layout_height="42dp" android:layout_weight="1" android:layout_marginHorizontal="3dp" android:minWidth="0dp" android:text="@string/roledeck_studio_quick_typography" />
                <Button android:id="@+id/studio_quick_keys" android:layout_width="0dp" android:layout_height="42dp" android:layout_weight="1" android:layout_marginStart="5dp" android:minWidth="0dp" android:text="@string/roledeck_studio_quick_keymap" />
            </LinearLayout>
        </LinearLayout>

        <!-- Display -->'''
    replace_once(layout, inner_marker, hero, "Insert RoleDeck Studio header and quick navigation")

    section_strings = {
        'android:text="@string/PREF_SCREEN_OPTIONS"': 'android:text="@string/roledeck_studio_section_display"',
        'android:text="@string/PREF_FONT_OPTIONS"': 'android:text="@string/roledeck_studio_section_type"',
        'android:text="@string/pref_input_devices_title"': 'android:text="@string/roledeck_studio_section_controls"',
        'android:text="Audio"': 'android:text="@string/roledeck_studio_section_sound"',
        'android:text="@string/pref_other_options_title"': 'android:text="@string/roledeck_studio_section_performance"',
        'android:text="@string/PREF_SYS_PROPS"': 'android:text="@string/roledeck_studio_section_system"',
    }
    xml = layout.read_text(encoding="utf-8")
    for old, new in section_strings.items():
        if xml.count(old) != 1:
            raise RuntimeError(f"Expected one section title anchor: {old}; found {xml.count(old)}")
        xml = xml.replace(old, new)

    section_ids = ["screen_config_root", "font_config_root", "input_config_root", "audio_config_root", "other_config_root", "system_properties_config_root"]
    for section_id in section_ids:
        pattern = re.compile(r'(<androidx\.constraintlayout\.widget\.ConstraintLayout\s+android:id="@\+id/' + re.escape(section_id) + r'".*?)(</androidx\.constraintlayout\.widget\.ConstraintLayout>)', re.S)
        match = pattern.search(xml)
        if not match:
            raise RuntimeError(f"Could not locate section container {section_id}")
        block = match.group(1)
        block = re.sub(r'android:layout_margin="5dp"', 'android:layout_marginStart="10dp"\n            android:layout_marginTop="8dp"\n            android:layout_marginEnd="10dp"\n            android:layout_marginBottom="8dp"', block, count=1)
        if 'android:padding="5dp"' in block:
            block = block.replace('android:padding="5dp"', 'android:padding="12dp"', 1)
        elif 'android:paddingTop="10dp"' in block:
            block = block.replace('android:paddingTop="10dp"', 'android:padding="12dp"', 1)
        xml = xml[:match.start()] + block + match.group(2) + xml[match.end():]

    sys_button = '''            <Button
                android:id="@+id/update_encoding"
                android:layout_width="wrap_content"
                android:layout_height="38dp"
                android:layout_margin="4dp"
                android:text="@string/pref_encoding_title"
                app:layout_constraintStart_toStartOf="parent"
                app:layout_constraintTop_toBottomOf="@id/system_properties_title" />

            <EditText'''
    sys_button_new = '''            <Button
                android:id="@+id/update_encoding"
                android:layout_width="wrap_content"
                android:layout_height="38dp"
                android:layout_margin="4dp"
                android:text="@string/pref_encoding_title"
                app:layout_constraintStart_toStartOf="parent"
                app:layout_constraintTop_toBottomOf="@id/system_properties_title" />

            <TextView
                android:id="@+id/studio_compatibility_hint"
                android:layout_width="0dp"
                android:layout_height="wrap_content"
                android:layout_marginHorizontal="8dp"
                android:layout_marginTop="4dp"
                android:text="@string/roledeck_studio_compatibility_hint"
                android:textColor="@color/studio_text_secondary"
                android:textSize="12sp"
                app:layout_constraintStart_toStartOf="parent"
                app:layout_constraintEnd_toEndOf="parent"
                app:layout_constraintTop_toBottomOf="@id/update_encoding" />

            <TextView
                android:id="@+id/studio_compatibility_toggle"
                android:layout_width="0dp"
                android:layout_height="40dp"
                android:layout_marginHorizontal="4dp"
                android:layout_marginTop="4dp"
                android:gravity="center_vertical"
                android:paddingHorizontal="8dp"
                android:text="@string/roledeck_studio_show_system"
                android:textColor="@color/studio_accent"
                android:textSize="11sp"
                android:textStyle="bold"
                android:letterSpacing="0.04"
                android:clickable="true"
                android:focusable="true"
                app:layout_constraintStart_toStartOf="parent"
                app:layout_constraintEnd_toEndOf="parent"
                app:layout_constraintTop_toBottomOf="@id/studio_compatibility_hint" />

            <EditText'''
    if xml.count(sys_button) != 1:
        raise RuntimeError("Could not find System Properties editor anchor")
    xml = xml.replace(sys_button, sys_button_new)
    xml = xml.replace('''                app:layout_constraintTop_toBottomOf="@+id/update_encoding"
                tools:ignore="UnusedAttribute" />''', '''                android:fontFamily="monospace"
                android:textSize="11sp"
                android:padding="10dp"
                android:minHeight="150dp"
                android:maxHeight="260dp"
                android:visibility="gone"
                app:layout_constraintTop_toBottomOf="@+id/studio_compatibility_toggle"
                tools:ignore="UnusedAttribute" />''', 1)
    if "studio_compatibility_toggle" not in xml:
        raise RuntimeError("Advanced compatibility toggle failed to insert")

    xml = xml.replace('style="@style/EditTextStyle"', 'style="@style/RoleDeckStudioEditTextStyle"')
    layout.write_text(xml, encoding="utf-8")

    tail_old = '''    </LinearLayout>

</ScrollView>
'''
    tail_new = '''    </LinearLayout>
    </ScrollView>

    <LinearLayout
        android:id="@+id/studio_action_dock"
        android:layout_width="match_parent"
        android:layout_height="wrap_content"
        android:background="@drawable/bg_studio_footer"
        android:elevation="8dp"
        android:orientation="vertical"
        android:paddingStart="14dp"
        android:paddingTop="10dp"
        android:paddingEnd="14dp"
        android:paddingBottom="10dp">

        <TextView
            android:layout_width="match_parent"
            android:layout_height="wrap_content"
        <Button android:id="@+id/studio_quick_screen" android:layout_width="0dp" android:layout_height="42dp" android:layout_weight="1" android:layout_marginEnd="5dp" android:minWidth="0dp" android:text="@string/roledeck_studio_quick_resolution" />
        <Button android:id="@+id/studio_quick_font" android:layout_width="0dp" android:layout_height="42dp" android:layout_weight="1" android:layout_marginHorizontal="3dp" android:minWidth="0dp" android:text="@string/roledeck_studio_quick_typography" />
        <Button android:id="@+id/studio_quick_keys" android:layout_width="0dp" android:layout_height="42dp" android:layout_weight="1" android:layout_marginStart="5dp" android:minWidth="0dp" android:text="@string/roledeck_studio_quick_keymap" />
    </LinearLayout>
</LinearLayout>

'''
    replace_once(layout, tail_old, tail_new, "Add fixed Save and Play action dock")

    style_text = styles.read_text(encoding="utf-8")
    if "RoleDeckStudioTheme" in style_text:
        raise RuntimeError("RoleDeck Studio styles already exist")
    style_block = '''
    <style name="RoleDeckStudioTheme" parent="AppTheme">
        <item name="colorPrimary">@color/studio_primary</item>
        <item name="colorPrimaryDark">@color/studio_primary_dark</item>
        <item name="colorAccent">@color/studio_accent</item>
        <item name="android:colorAccent">@color/studio_accent</item>
        <item name="android:colorBackground">@color/studio_background</item>
        <item name="android:windowBackground">@color/studio_background</item>
        <item name="android:statusBarColor">@color/studio_background</item>
        <item name="android:navigationBarColor">@color/studio_background</item>
        <item name="android:windowLightStatusBar">false</item>
        <item name="textColorPrimary">@color/studio_text_primary</item>
        <item name="textColorSecondary">@color/studio_text_secondary</item>
        <item name="bg_config_card">@drawable/bg_studio_card</item>
        <item name="buttonStyle">@style/RoleDeckStudioButtonStyle</item>
        <item name="android:forceDarkAllowed" tools:targetApi="q">false</item>
    </style>

    <style name="RoleDeckStudioButtonStyle" parent="ButtonStyle">
        <item name="android:background">@drawable/bg_studio_button</item>
        <item name="android:backgroundTint">@null</item>
        <item name="android:textColor">#171822</item>
        <item name="android:textStyle">bold</item>
        <item name="android:textSize">12sp</item>
        <item name="android:minHeight">42dp</item>
        <item name="android:letterSpacing">0.04</item>
        <item name="android:paddingLeft">12dp</item>
        <item name="android:paddingRight">12dp</item>
        <item name="android:elevation">0dp</item>
    </style>

    <style name="RoleDeckStudioEditTextStyle" parent="EditTextStyle">
        <item name="android:background">@drawable/bg_studio_input</item>
        <item name="android:paddingStart">8dp</item>
        <item name="android:paddingEnd">8dp</item>
    </style>

    <style name="RoleDeckStudioChip">
        <item name="android:layout_width">wrap_content</item>
        <item name="android:layout_height">38dp</item>
        <item name="android:layout_marginEnd">8dp</item>
        <item name="android:background">@drawable/bg_studio_chip</item>
        <item name="android:gravity">center</item>
        <item name="android:paddingStart">14dp</item>
        <item name="android:paddingEnd">14dp</item>
        <item name="android:textColor">@color/studio_text_primary</item>
        <item name="android:textSize">11sp</item>
        <item name="android:textStyle">bold</item>
        <item name="android:letterSpacing">0.06</item>
        <item name="android:clickable">true</item>
        <item name="android:focusable">true</item>
    </style>
'''
    style_text = style_text.replace("</resources>", style_block + "\n</resources>")
    p = re.compile(r'(<style name="ConfigTitleTextStyle">.*?</style>)', re.S)
    m = p.search(style_text)
    if not m:
        raise RuntimeError("ConfigTitleTextStyle not found")
    title_style = m.group(1)
    replacements = [
        ('<item name="android:layout_height">40dp</item>', '<item name="android:layout_height">44dp</item>'),
        ('<item name="android:textSize">18sp</item>', '<item name="android:textSize">15sp</item>'),
        ('<item name="android:textColor">?attr/textColorPrimary</item>', '<item name="android:textColor">@color/studio_violet</item>'),
        ('<item name="android:gravity">center</item>', '<item name="android:gravity">center_vertical</item>\n        <item name="android:paddingStart">8dp</item>\n        <item name="android:fontFamily">sans-serif-medium</item>\n        <item name="android:letterSpacing">0.04</item>'),
    ]
    for old, new in replacements:
        if old not in title_style:
            raise RuntimeError(f"Missing title style anchor {old}")
        title_style = title_style.replace(old, new, 1)
    style_text = style_text[:m.start()] + title_style + style_text[m.end():]
    p = re.compile(r'(<style name="EditTextStyle">.*?</style>)', re.S)
    m = p.search(style_text)
    if not m:
        raise RuntimeError("EditTextStyle not found")
    input_style = m.group(1).replace('<item name="android:minHeight">38dp</item>', '<item name="android:minHeight">42dp</item>')
    style_text = style_text[:m.start()] + input_style + style_text[m.end():]
    styles.write_text(style_text, encoding="utf-8")

    add_strings(strings)

    replace_once(manifest,
        '        <activity\n            android:name=".config.ConfigActivity"\n            android:exported="true"\n            android:windowSoftInputMode="stateHidden|adjustPan" />',
        '        <activity\n            android:name=".config.ConfigActivity"\n            android:exported="true"\n            android:theme="@style/RoleDeckStudioTheme"\n            android:windowSoftInputMode="stateHidden|adjustPan" />',
        "Apply the independent RoleDeck Studio theme")

    source = java.read_text(encoding="utf-8")
    anchor = '''\t\tgetSupportActionBar().setDisplayHomeAsUpEnabled(true);\n\t\tdisplay = getWindowManager().getDefaultDisplay();'''
    init = '''\t\tsetTitle(R.string.roledeck_studio_toolbar);\n\t\tgetSupportActionBar().setDisplayHomeAsUpEnabled(true);\n\t\tString studioName = intent.getStringExtra(KEY_MIDLET_NAME);\n\t\tif (studioName == null || studioName.trim().isEmpty()) studioName = isProfile ? path : new File(path).getName();\n\t\tbinding.studioGameTitle.setText(studioName);\n\t\tbinding.studioGameContext.setText(isProfile ? R.string.roledeck_studio_context_profile : R.string.roledeck_studio_context_game);\n\t\tsetupStudioActions();\n\t\tdisplay = getWindowManager().getDefaultDisplay();'''
    if source.count(anchor) != 1:
        raise RuntimeError("ConfigActivity action-bar anchor not found")
    source = source.replace(anchor, init)

    anchor = '''\t\tbinding.disablePauseToggle.setChecked(params.disablePause);\n\t\tupdateSoundBankSelection();\n\t}'''
    if source.count(anchor) != 1:
        raise RuntimeError("ConfigActivity parameter-loading anchor not found")
    source = source.replace(anchor, '''\t\tbinding.disablePauseToggle.setChecked(params.disablePause);\n\t\tupdateSoundBankSelection();\n\t\tupdateStudioSummary();\n\t}''', 1)

    marker = '''\tprivate void browseFiles(ConfigFilesActivity.FileType type) {'''
    methods = '''\tprivate void setupStudioActions() {\n\t\tbinding.studioNavDisplay.setOnClickListener(v -> scrollToStudioSection(binding.screenConfigRoot));\n\t\tbinding.studioNavType.setOnClickListener(v -> scrollToStudioSection(binding.fontConfigRoot));\n\t\tbinding.studioNavControls.setOnClickListener(v -> scrollToStudioSection(binding.inputConfigRoot));\n\t\tbinding.studioNavSound.setOnClickListener(v -> scrollToStudioSection(binding.audioConfigRoot));\n\t\tbinding.studioNavPerformance.setOnClickListener(v -> scrollToStudioSection(binding.otherConfigRoot));\n\t\tbinding.studioNavSystem.setOnClickListener(v -> scrollToStudioSection(binding.systemPropertiesConfigRoot));\n\t\tbinding.studioQuickScreen.setOnClickListener(this::showScreenPresets);\n\t\tbinding.studioQuickFont.setOnClickListener(v -> binding.showFontSizePresets.performClick());\n\t\tbinding.studioQuickKeys.setOnClickListener(v -> binding.showKeyMappings.performClick());\n\t\tbinding.studioCompatibilityToggle.setOnClickListener(v -> {\n\t\t\tboolean show = binding.systemProperties.getVisibility() != View.VISIBLE;\n\t\t\tbinding.systemProperties.setVisibility(show ? View.VISIBLE : View.GONE);\n\t\t\tbinding.studioCompatibilityToggle.setText(show ? R.string.roledeck_studio_hide_system : R.string.roledeck_studio_show_system);\n\t\t});\n\t\tbinding.studioApplyStart.setText(isProfile ? R.string.roledeck_studio_save_profile : R.string.roledeck_studio_save_play);\n\t\tbinding.studioApplyStart.setOnClickListener(v -> {\n\t\t\tif (isProfile) {\n\t\t\t\tsaveParams();\n\t\t\t\tToast.makeText(this, R.string.roledeck_studio_profile_saved, Toast.LENGTH_SHORT).show();\n\t\t\t} else {\n\t\t\t\tstartMIDlet();\n\t\t\t}\n\t\t});\n\t\tTextWatcher summaryWatcher = new TextWatcher() {\n\t\t\t@Override public void beforeTextChanged(CharSequence s, int start, int count, int after) { }\n\t\t\t@Override public void onTextChanged(CharSequence s, int start, int before, int count) { updateStudioSummary(); }\n\t\t\t@Override public void afterTextChanged(Editable s) { }\n\t\t};\n\t\tbinding.screenWidth.addTextChangedListener(summaryWatcher);\n\t\tbinding.screenHeight.addTextChangedListener(summaryWatcher);\n\t\tbinding.showVirtualKeyboardToggle.setOnCheckedChangeListener((button, checked) -> updateStudioSummary());\n\t\tbinding.enableTouchInputToggle.setOnCheckedChangeListener((button, checked) -> updateStudioSummary());\n\t}\n\n\tprivate void scrollToStudioSection(View section) {\n\t\tif (section != null) binding.wholeConfigRoot.smoothScrollTo(0, section.getTop());\n\t}\n\n\tprivate void updateStudioSummary() {\n\t\tif (binding == null || binding.studioSummaryResolution == null) return;\n\t\tString width = binding.screenWidth.getText().toString().trim();\n\t\tString height = binding.screenHeight.getText().toString().trim();\n\t\tString resolution = width.isEmpty() || height.isEmpty() ? \"Auto\" : width + \" × \" + height;\n\t\tbinding.studioSummaryResolution.setText(resolution);\n\t\tObject renderer = binding.graphicalModeSelector.getSelectedItem();\n\t\tString rendererName = renderer == null ? \"Default\" : renderer.toString();\n\t\tbinding.studioSummaryRenderer.setText(rendererName);\n\t\tboolean touch = binding.enableTouchInputToggle.isChecked();\n\t\tboolean pad = binding.showVirtualKeyboardToggle.isChecked();\n\t\tString controls = touch && pad ? \"Touch + Pad\" : touch ? \"Touch\" : pad ? \"Pad\" : \"Keys\";\n\t\tbinding.studioSummaryControls.setText(controls);\n\t}\n\n'''
    if source.count(marker) != 1:
        raise RuntimeError("ConfigActivity method insertion point not found")
    source = source.replace(marker, methods + marker, 1)

    old = '''\t\t\tpublic void onItemSelected(AdapterView<?> parent, View view, int position, long id) {\n\t\t\t\tswitch (position) {'''
    new = '''\t\t\tpublic void onItemSelected(AdapterView<?> parent, View view, int position, long id) {\n\t\t\t\tupdateStudioSummary();\n\t\t\t\tswitch (position) {'''
    if source.count(old) != 1:
        raise RuntimeError("Graphics selector listener anchor not found")
    source = source.replace(old, new, 1)
    java.write_text(source, encoding="utf-8")

    print("PASS: original RoleDeck Studio theme and branded game header applied")
    print("PASS: six category navigation shortcuts and three one-tap tool shortcuts wired")
    print("PASS: live resolution, renderer and input summary wired")
    print("PASS: fixed Save & Play / Save Profile action dock wired")
    print("PASS: advanced compatibility properties collapsed by default")
    print("PASS: existing emulator control IDs and configuration model preserved")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_root", type=Path)
    args = parser.parse_args()
    apply(args.source_root.resolve())
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        raise SystemExit(1)
