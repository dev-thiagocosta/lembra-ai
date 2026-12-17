# PyInstaller: gera dist/LembraAi/LembraAi.exe (sem console)
import os
datas = [("config.json", ".")]
a = Analysis(["app.py"], pathex=["."], binaries=[], datas=datas,
             hiddenimports=["core"], hookspath=[], runtime_hooks=[],
             excludes=[], noarchive=False)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="LembraAi",
          debug=False, strip=False, upx=False, console=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="LembraAi")
