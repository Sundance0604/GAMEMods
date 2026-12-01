"""Build the derivative from a user-supplied, hash-checked upstream folder."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent


def sha(data):
    return hashlib.sha256(data).hexdigest()


def relative(name):
    path = PurePosixPath(name)
    if path.is_absolute() or not path.parts or any(p in ('..', '.') or ':' in p or '\\' in p for p in path.parts):
        raise ValueError(f'Unsafe relative path: {name}')
    return Path(*path.parts)


def build(source, output):
    source, output = source.resolve(strict=True), output.resolve()
    if source == output or source in output.parents or output in source.parents:
        raise ValueError('Source and output must be separate folders, without nesting.')
    if output.exists():
        raise ValueError('Output already exists. Choose a new folder; no files were overwritten.')
    baseline = json.loads((HERE/'baseline.json').read_text(encoding='utf-8'))
    patch = json.loads((HERE/'changes.json').read_text(encoding='utf-8'))
    if patch['format'] != 'civ6-byte-edits-v1':
        raise ValueError('Unsupported patch format.')
    files = {}
    for name, expected in baseline['files'].items():
        candidate = source/relative(name)
        if not candidate.resolve().is_relative_to(source):
            raise ValueError(f'Source file resolves outside source folder: {name}')
        data = candidate.read_bytes()
        if sha(data) != expected:
            raise ValueError(f'Upstream version does not match: {name}')
        files[name] = data
    for change in patch['changes']:
        name = change['path']
        relative(name)
        before = files.get(name, b'')
        if change['before_sha256'] is None:
            if name in files:
                raise ValueError(f'Added file already exists: {name}')
        elif sha(before) != change['before_sha256']:
            raise ValueError(f'Patch baseline mismatch: {name}')
        cursor, chunks = 0, []
        for edit in change['edits']:
            offset, count = edit['offset'], edit['delete']
            if not (cursor <= offset <= offset+count <= len(before)):
                raise ValueError(f'Invalid byte edit: {name}')
            chunks.extend([before[cursor:offset], edit['insert'].encode('utf-8')])
            cursor = offset+count
        after = b''.join(chunks)+before[cursor:]
        if change['kind'] == 'delete':
            del files[name]
        else:
            if sha(after) != change['after_sha256']:
                raise ValueError(f'Patched file hash mismatch: {name}')
            files[name] = after
    result = {name:sha(data) for name,data in files.items()}
    if result != baseline['result_files']:
        raise ValueError('Result file list or hashes do not match the release manifest.')
    # Validate every input and planned output before creating any output file.
    output.mkdir(parents=True, exist_ok=False)
    for name,data in sorted(files.items()):
        path = output/relative(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(data)
    print(f'Built and verified {len(files)} files: {output.name}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True, help='Original Infinite_Civilization_5UA_5LA_8UU folder')
    parser.add_argument('--output', type=Path, required=True, help='New, nonexistent output folder')
    args = parser.parse_args()
    try:
        build(args.source, args.output)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f'Patch stopped: {error}\n')
