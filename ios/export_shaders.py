"""Export iOS Metal sources using the Mac launcher's shader warm-up scene."""
import argparse
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

PORT = Path(__file__).resolve().parents[1]


def manifest(shaders):
    return ''.join(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n'
                   for path in sorted(shaders.glob('*.bin')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('game', type=Path, help='extracted game folder')
    parser.add_argument('output', type=Path, help='new shader directory')
    parser.add_argument('--exe', type=Path, default=PORT / 'Jet2')
    args = parser.parse_args()
    game = args.game.resolve()
    output = args.output.resolve()
    if not (game / 'default.xbe').is_file() or not (game / 'Media').is_dir():
        parser.error('expected default.xbe and Media in the game folder')
    if output.exists():
        parser.error('choose a new directory to avoid mixing shader sets')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        root = Path(temp)
        shaders = root / 'shaders'
        shaders.mkdir()
        (root / 'save').mkdir()
        ini = root / 'jsrf.ini'
        ini.write_text('sync=0\ncustommusic=0\nvsync=0\nrenderscale=67\nmsaa=1\nlogic=60\n')
        env = {k: v for k, v in os.environ.items() if not k.startswith('JSRF_')}
        env.update(JET2_IOS_SHADERS=str(shaders), JSRF_DATA=str(game), JSRF_SAVE=str(root / 'save'),
                   JSRF_INI=str(ini), JSRF_START='1,20,2', JSRF_AUTO='1', JSRF_SPECS='0',
                   JSRF_BACKGROUND='1', JSRF_MUTE='1', JSRF_INPUTLOG='0', JSRF_DISCORD='-')
        subprocess.run([args.exe.resolve()], cwd=root, env=env, check=True, timeout=300)
        log = (root / 'logs/specs.log').read_text(errors='replace')
        files = list(shaders.glob('*.bin'))
        if 'ended: specs' not in log or 'shader failed:' in log or not files:
            raise SystemExit('Shader warm-up failed. See the exporter output.')
        for path in files:
            source = path.read_bytes()
            if not source.endswith(b'}\n\n') or b'\0' in source:
                raise SystemExit(f'Invalid Metal source in {path.name}')
        (shaders / 'ios.sha256').write_text(manifest(shaders))
        shaders.rename(output)
        print(f'Exported {len(files)} iOS shaders to {output}')


if __name__ == '__main__':
    main()
