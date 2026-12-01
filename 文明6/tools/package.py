"""Package only the four standalone mods, never upstream third-party bundles."""
import hashlib
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT/'安装包'
MODS = [
    ROOT/'自由共同体/FreeCommunity_V2_1',
    ROOT/'六合一万神殿/Nature_Goddess_6in1',
    ROOT/'AI海军强化/Civ6_RealStrategy_Naval_Challenge_v2',
    ROOT/'AI时代递增/Last_Stand_AI_Era_Escalation',
]


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    checksums = []
    for folder in MODS:
        if not list(folder.glob('*.modinfo')):
            raise ValueError(f'Manifest missing: {folder.name}')
        archive = OUTPUT/(folder.name+'.zip')
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as output:
            for path in sorted(folder.rglob('*')):
                if path.is_file():
                    entry = zipfile.ZipInfo(path.relative_to(folder.parent).as_posix(), (1980,1,1,0,0,0))
                    entry.compress_type = zipfile.ZIP_DEFLATED
                    entry.external_attr = 0o100644 << 16
                    output.writestr(entry, path.read_bytes())
        with zipfile.ZipFile(archive) as check:
            if check.testzip() is not None:
                raise ValueError(f'Archive integrity failed: {archive.name}')
        checksums.append(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name)
        print(f'Packaged {folder.name}')
    (OUTPUT/'SHA256SUMS.txt').write_text('\n'.join(checksums)+'\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
