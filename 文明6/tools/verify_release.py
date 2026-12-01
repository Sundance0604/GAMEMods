"""Check manifest references, package contents, hashes, and local documentation links."""
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

from package import MODS, OUTPUT, ROOT


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    manifests, xmls, archives, links = 0, 0, 0, 0
    for folder in MODS:
        for path in folder.rglob('*'):
            if path.suffix in ('.xml','.modinfo','.artdef','.dep'):
                ET.parse(path)
                xmls += 1
        manifest = next(folder.glob('*.modinfo'))
        document = ET.parse(manifest).getroot()
        require(bool(document.get('id')), 'Mod ID missing')
        for file in document.findall('Files/File'):
            require((folder/file.text).is_file(), f'Manifest file missing: {folder.name}/{file.text}')
        for file in document.findall('.//File'):
            require((folder/file.text).is_file(), f'Action file missing: {folder.name}/{file.text}')
        manifests += 1
        expected = {p.relative_to(folder.parent).as_posix():p.read_bytes() for p in folder.rglob('*') if p.is_file()}
        with zipfile.ZipFile(OUTPUT/(folder.name+'.zip')) as archive:
            require(archive.testzip() is None, 'Archive integrity failure')
            actual = {name:archive.read(name) for name in archive.namelist()}
        require(actual == expected, f'Package differs from source: {folder.name}')
        archives += 1
    for line in (OUTPUT/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        expected, name = line.split('  ',1)
        require(hashlib.sha256((OUTPUT/name).read_bytes()).hexdigest() == expected, f'Checksum mismatch: {name}')
    report = json.loads((ROOT/'自由共同体/tools/validation.json').read_text(encoding='utf-8'))
    require(report['sha256'] == hashlib.sha256((OUTPUT/'FreeCommunity_V2_1.zip').read_bytes()).hexdigest(), 'Free Community validation archive differs from published package')
    for doc in [ROOT.parent/'README.md', *ROOT.rglob('*.md')]:
        for target in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8-sig')):
            if '://' in target or target.startswith('#'):
                continue
            target = target.split('#',1)[0]
            require((doc.parent/target).exists(), f'Broken local document link in {doc.name}: {target}')
            links += 1
    print(json.dumps({'status':'passed','mod_manifests':manifests,'xml_documents':xmls,'packages_matching_source':archives,'local_document_links':links,'free_community_database_checks':report['passed']},ensure_ascii=False))


if __name__ == '__main__':
    main()
