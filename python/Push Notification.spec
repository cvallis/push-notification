# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['push_notification.py'],
    pathex=[],
    binaries=[],
    datas=[('game_data.json', '.'), ('assets', 'assets'), ('config.json', '.')],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Push Notification',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['build/PushNotification.icns'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Push Notification',
)
app = BUNDLE(
    coll,
    name='Push Notification.app',
    icon='build/PushNotification.icns',
    bundle_identifier='com.pushnotification.game',
)
