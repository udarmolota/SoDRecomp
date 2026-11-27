"""Generates the title update's code for the PC build (ppc_tu6/), beside the base game's
(ppc/): XenonRecomp with config/SoD_tu.toml into build/ppc_tu6_gen, the names prefixed, then
only the files that changed copied over, so ninja rebuilds just those. After DAORecomp's
scripts/recomp.cmd tu6, prefix_symbols.py and sync_dir.py.

The prefix gives the update's code names of its own, so both builds link into one
executable: sub_XXXXXXXX (and its __imp__ twin), the register save/restore helpers, the entry
point and PPCFuncMappings get it. Imports (__imp__<export>) keep their names: both builds
share the runtime's kernel. The phone needs none of this: it translates one build only
(android/profile/recipe.json.in).

Needs extracted/game/default.xex and extracted/tu/default.xexp (the player's own files), and
the patched XenonRecomp built (build/xenonrecomp, or XENONRECOMP=<exe>; XR_SRC=<checkout> for
its ppc_context.h, default XenonRecomp/).

usage: recomp_tu.py
"""
import filecmp
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PREFIX = 'tu6'
EXE = Path(os.environ.get('XENONRECOMP', ROOT / 'build' / 'xenonrecomp' / 'XenonRecomp' / 'XenonRecomp.exe'))
CONTEXT = Path(os.environ.get('XR_SRC', ROOT / 'XenonRecomp')) / 'XenonUtils' / 'ppc_context.h'
GEN = ROOT / 'build' / 'ppc_tu6_gen'
OUT = ROOT / 'ppc_tu6'


def translate():
    shutil.rmtree(GEN, ignore_errors=True)
    GEN.mkdir(parents=True)
    # XenonRecomp writes to the config's out_directory_path: a copy that points at GEN.
    config = ROOT / 'config' / 'SoD_tu.toml'
    text, n = re.subn(r'^out_directory_path = .*$', f'out_directory_path = "{GEN.as_posix()}"',
                      config.read_text(encoding='utf-8'), count=1, flags=re.M)
    if n != 1:
        sys.exit(f'{config} has no out_directory_path')
    temporary = config.with_name('SoD_tu.gen.toml')
    temporary.write_text(text, encoding='utf-8', newline='\n')
    try:
        run = subprocess.run([str(EXE), temporary.name, str(CONTEXT)], cwd=config.parent,
                             capture_output=True, text=True)
    finally:
        temporary.unlink()
    # Anything but the progress lines is a message to read (a clean run has none).
    messages = [line for line in (run.stdout + run.stderr).splitlines()
                if line.strip() and 'Recompiling functions' not in line]
    for line in messages[:40]:
        print(line)
    if run.returncode:
        sys.exit(f'XenonRecomp failed (exit code {run.returncode})')
    return len(messages)


def prefix():
    """Already prefixed names are left alone, so running it twice changes nothing."""
    rules = [
        # Not \\b at the start: the names also follow __imp__ (an underscore).
        (re.compile(rf'(?<![0-9A-Za-z])(?<!{PREFIX}_)sub_(?=[0-9A-F]{{8}}\b)'), PREFIX + '_sub_'),
        (re.compile(r'(?<![0-9A-Za-z])__(rest|save)(gprlr|fpr|vmx)_(\d+)\b'),
         lambda m: f'__{PREFIX}_{m.group(1)}{m.group(2)}_{m.group(3)}'),
        (re.compile(r'(?<![0-9A-Za-z])_xstart\b'), f'_{PREFIX}_xstart'),
        (re.compile(r'\bPPCFuncMappings\b'), f'PPCFuncMappings_{PREFIX}'),
    ]
    for path in sorted(GEN.iterdir()):
        if path.suffix not in ('.cpp', '.h'):
            continue
        text = path.read_text(encoding='utf-8')
        new = text
        for pattern, replacement in rules:
            new = pattern.sub(replacement, new)
        if new != text:
            path.write_text(new, encoding='utf-8', newline='\n')


def sync():
    OUT.mkdir(exist_ok=True)
    names = {p.name for p in GEN.iterdir()}
    changed = 0
    for name in sorted(names):
        source, target = GEN / name, OUT / name
        if not target.exists() or not filecmp.cmp(source, target, shallow=False):
            shutil.copyfile(source, target)
            changed += 1
    removed = 0
    for path in OUT.iterdir():
        if path.name not in names:
            path.unlink()
            removed += 1
    return changed, removed, len(names) - changed


def main():
    for needed in (EXE, CONTEXT, ROOT / 'extracted' / 'game' / 'default.xex', ROOT / 'extracted' / 'tu' / 'default.xexp'):
        if not needed.is_file():
            sys.exit(f'No {needed}')
    messages = translate()
    prefix()
    changed, removed, unchanged = sync()
    print(f'{OUT}: {changed} files updated, {removed} removed, {unchanged} unchanged; '
          f'{messages} XenonRecomp message(s)')


if __name__ == '__main__':
    main()
