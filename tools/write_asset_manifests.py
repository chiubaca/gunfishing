"""Write the character asset inventories and V4 SHA-256 checksum list."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]/'assets/characters'
ASSETS = {
    'angler-v4': {
        'version': '4.0.0',
        'blender_version': '4.5',
        'paths': {
            'source': 'source/angler-v4.blend',
            'export': 'export/angler-v4.glb',
            'texture': 'textures/angler-v4-atlas.png',
            'demo': 'demo/technique-demo.html',
            'review': 'review/review.md',
            'delivery': 'delivery/angler-v4-delivery.zip',
        },
        'counts': {'hero_triangles': 17507, 'hero_bones': 30, 'rod_bones': 6},
    },
    'angler-locomotion': {
        'version': '1.0.0',
        'blender_version': '4.5',
        'paths': {
            'source': 'source/angler-locomotion.blend',
            'export': 'export/angler-locomotion.glb',
            'preview': 'preview',
            'review': 'review/walk-review.md',
        },
        # The export has the same hero geometry plus a belt-cloth bone, and no rod.
        'counts': {'hero_triangles': 17507, 'hero_bones': 31},
    },
}
LFS_HEADER = b'version https://git-lfs.github.com/spec/v1\n'


def file_record(root, path):
    relative = path.relative_to(root).as_posix()
    with path.open('rb') as stream:
        if stream.read(len(LFS_HEADER)) == LFS_HEADER:
            raise ValueError(f'Fetch the Git LFS contents before hashing {path}')
        stream.seek(0)
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'path': relative, 'size': path.stat().st_size, 'sha256': digest}


def write_manifest(asset, metadata, *, checksums=False):
    root = ROOT/asset
    for relative in metadata['paths'].values():
        if not (root/relative).exists():
            raise FileNotFoundError(root/relative)
    excluded = {root/'manifest.json'}
    checksum_path = root/'checksums.sha256'
    if checksums:
        excluded.add(checksum_path)
    files = sorted(path for path in root.rglob('*') if path.is_file() and path not in excluded)
    records = [file_record(root, path) for path in files]
    if checksums:
        # The manifest records this list's digest, so the list cannot hash the manifest.
        checksum_path.write_text(
            ''.join(f"{item['sha256']}  {item['path']}\n" for item in records), encoding='utf-8'
        )
        records.append(file_record(root, checksum_path))
    manifest = {'asset': asset, **metadata, 'files': sorted(records, key=lambda item: item['path'])}
    (root/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf-8')


def main():
    for asset, metadata in ASSETS.items():
        write_manifest(asset, metadata, checksums=(asset == 'angler-v4'))


if __name__ == '__main__':
    main()
