"""Budowanie samodzielnego PenBridge i paczki ZIP dla Windows x64."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
RELEASE = 'PenBridge-1.0'
DIRECTORIES = ('runtime', 'desktop-assets', 'web-assets')
ROOT_FILES = ('LICENSE', 'docs/THIRD-PARTY-NOTICES.md', 'docs/BUILD.md', 'docs/README.txt',
              'src/PenBridge.ps1', 'src/bridge.py', 'src/screen.py', 'src/pad.html')
TESTS = ('test_bridge.py', 'test_preview.py', 'test_pad.js', 'test_preview.js')


def release_files():
    files = [ROOT / name for name in ROOT_FILES]
    for folder in DIRECTORIES:
        files.extend(p for p in (ROOT / folder).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    return sorted(files)


def write_archive(path, files, prefix='', launcher=None):
    with ZipFile(path, 'x', ZIP_DEFLATED, compresslevel=6) as archive:
        for file in files:
            archive.write(file, prefix + file.relative_to(ROOT).as_posix())
        if launcher is not None:
            archive.write(launcher, prefix + 'PenBridge.exe')


def build(verify_only=False):
    if not (ROOT / 'runtime/python.exe').is_file():
        raise SystemExit('Missing bundled Python. See docs/BUILD.md.')

    destination = ROOT / 'wydanie-1.0'
    if not verify_only:
        destination.mkdir(exist_ok=True)
    windows = Path(os.environ['SystemRoot'])
    compiler = windows / 'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    command = [str(compiler), '/nologo', '/target:winexe', '/platform:x64', '/optimize+', '/warnaserror+',
               '/win32icon:desktop-assets/penbridge.ico', '/reference:System.Windows.Forms.dll',
               '/reference:System.IO.Compression.dll']
    files = release_files()
    archive_name = f'{RELEASE}-Windows-x64.zip'
    with tempfile.TemporaryDirectory(prefix='penbridge-build-', dir=ROOT) as folder:
        work = Path(folder)
        payload, launcher, exe = (work / name for name in ('payload.zip', 'PenBridge.exe', 'single.exe'))
        write_archive(payload, files)
        subprocess.run(command + ['/out:' + str(exe), f'/resource:{payload},PenBridge.payload.zip',
                                  str(ROOT / 'src' / 'PenBridgeLauncher.cs')], cwd=ROOT, check=True)
        subprocess.run(command + ['/out:' + str(launcher), str(ROOT / 'src' / 'PenBridgeLauncher.cs')], cwd=ROOT, check=True)
        archive = work / archive_name
        write_archive(archive, files, prefix=f'{RELEASE}/', launcher=launcher)

        with ZipFile(archive) as distribution:
            if distribution.testzip() is not None:
                raise RuntimeError('Release archive failed CRC verification.')
            distribution.extractall(work / 'verify')

        verification = work / 'verify' / RELEASE
        (verification / 'tests').mkdir()
        for test in TESTS:
            shutil.copyfile(ROOT / 'tests' / test, verification / 'tests' / test)
        python = verification / 'runtime/python.exe'
        subprocess.run([str(python), '-B', '-X', 'utf8', '-m', 'unittest', 'discover', '-s', 'tests'],
                       cwd=verification, check=True)
        for test in TESTS[2:]:
            subprocess.run(['node.exe', f'tests/{test}'], cwd=verification, check=True)

        if verify_only:
            print('Verification complete. Existing release artifacts were left untouched.')
            return

        exe.replace(destination / 'PenBridge.exe')
        launcher.replace(ROOT / 'PenBridge.exe')
        archive.replace(ROOT / archive_name)

    lines = []
    for path in (destination / 'PenBridge.exe', ROOT / archive_name):
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f'{digest}  {path.relative_to(ROOT).as_posix()}')
    (ROOT / 'SHA256SUMS.txt').write_text('\n'.join(lines) + '\n', encoding='ascii')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--verify-only', action='store_true', help='Build and test without replacing artifacts.')
    build(verify_only=parser.parse_args().verify_only)
