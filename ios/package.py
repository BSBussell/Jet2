"""Builds and packages Jet2 for an iPhone or iPad with Xcode.

  python3 ios/package.py --shaders /path/to/ios-shaders --team TEAMID

Without --team the app is unsigned. Export the iOS shader cache on a Mac with
python3 ios/export_shaders.py game /path/to/ios-shaders before packaging.
"""
import argparse
import re
import shutil
from export_shaders import manifest
import subprocess
import sys
import zipfile
from pathlib import Path

PORT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PORT))
from build import IOS  # noqa: E402


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--shaders', type=Path, required=True, help='directory of exported iOS shader .bin files')
    parser.add_argument('--team', help='Apple development team ID for automatic signing')
    parser.add_argument('--bundle-id', default='io.github.2jet2set.jet2', help='application bundle identifier')
    parser.add_argument('--skip-build', action='store_true', help='package the existing device executable')
    args = parser.parse_args()
    shaders = args.shaders.resolve()
    if not shaders.is_dir() or not any(shaders.glob('*.bin')):
        parser.error('--shaders must contain exported iOS .bin files')
    receipt = shaders / 'ios.sha256'
    if not receipt.is_file() or receipt.read_text() != manifest(shaders):
        parser.error('use an intact shader set from ios/export_shaders.py')
    if not args.skip_build:
        run(sys.executable, PORT / 'build.py', '--target', IOS)
    binary = PORT / 'build/ios/Jet2'
    if not binary.is_file():
        sys.exit(f'Missing device executable: {binary}')
    version = (PORT / 'VERSION').read_text().strip()
    numbers = ([int(n) for n in re.findall(r'\d+', version)] + [0, 0, 0])[:3]
    derived = PORT / 'build/ios-package'
    app = derived / 'Build/Products/Release-iphoneos/Jet2.app'
    # The copy phase replaces the executable after Xcode's incremental signing checks.
    if app.exists():
        shutil.rmtree(app)
    signing = ['-allowProvisioningUpdates', '-allowProvisioningDeviceRegistration',
               f'DEVELOPMENT_TEAM={args.team}', 'CODE_SIGN_STYLE=Automatic'] if args.team else ['CODE_SIGNING_ALLOWED=NO']
    run('xcodebuild', '-project', PORT / 'ios/Jet2.xcodeproj', '-scheme', 'Jet2', '-configuration', 'Release',
        '-sdk', 'iphoneos', '-destination', 'generic/platform=iOS', '-derivedDataPath', derived, 'build', f'JET2_BINARY={binary}',
        f'JET2_SHADERS={shaders}', f'JET2_VERSION={version}', f'JET2_BUILD_VERSION={numbers[0] * 10000 + numbers[1] * 100 + numbers[2]}',
        f'PRODUCT_BUNDLE_IDENTIFIER={args.bundle_id}', *signing)
    if not (app / 'Jet2').is_file() or manifest(app / 'shaders') != receipt.read_text():
        sys.exit(f'Xcode did not produce the expected app: {app}')
    dist = PORT / 'dist'
    dist.mkdir(exist_ok=True)
    ipa = dist / f'Jet2-v{version}-ios.ipa'
    with zipfile.ZipFile(ipa, 'w', zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(app.rglob('*')):
            if path.is_file():
                archive.write(path, 'Payload/Jet2.app/' + path.relative_to(app).as_posix())
    print(f'{ipa}' + ('' if args.team else ' (unsigned)'))


if __name__ == '__main__':
    main()
