# PyInstaller: python -m PyInstaller packaging/car-mod-maker.spec   (run from the project folder)
# carkit is started by this same program (--carkit), as the packaged app brings no separate Python.
import pathlib
root = pathlib.Path(SPECPATH).parent
a = Analysis([str(root / 'car-mod-maker.py')], pathex=[str(root)],
             datas=[(str(root / 'carkit'), 'carkit'), (str(root / 'carmaker/web'), 'carmaker/web'), (str(root / 'carmaker/blender'), 'carmaker/blender'),
                    (str(root / 'README.md'), '.'), (str(root / 'LICENSE'), '.'), (str(root / 'COPYING'), '.'), (str(root / 'licenses'), 'licenses')],
             hiddenimports=['numpy', 'PIL.Image', 'PIL.ImageDraw', 'PIL.ImageEnhance', 'PIL.ImageFilter', 'PIL.ImageFont', 'PIL.PngImagePlugin',
                            'argparse', 'tomllib', 'zipfile', 'struct', 'shutil', 'json', 'csv'])
exe = EXE(PYZ(a.pure), a.scripts, [], exclude_binaries=True, name='car-mod-maker', console=True, hide_console='hide-early')
COLLECT(exe, a.binaries, a.datas, name='car-mod-maker')
