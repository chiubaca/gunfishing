"""Read-only Ankle 01 / Rough 01 GLB delta. Run with Blender background Python."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import struct

import bpy
import numpy as np
from mathutils.kdtree import KDTree

HERE = Path(__file__).resolve().parent
CONTROL = HERE.parents[1] / 'rough-01/candidate/angler-locomotion-rough'
ANKLE = HERE.parent / 'candidate/angler-ankle-01'
LOCKS = (
    ('d8b68782c43014a8b7ff5b6e6676303b5613b5b450fdc87fa49c43cda4cf4421',
     '9485979dc7ff4356b282561756d71e045f4bf55fa4a78fa3861788c9980c083b'),
    ('79fe5a06bc9a85d9ce098e70f01a342c04a124fc5dccba925ef4edd3c2eaf27e',
     'b05f62be6e6bc3774f65ff02f7ad712065f75c7e0e7a0c7e98258a5d11ac0b23'),
)


def glb(stem, locks):
    for ext, expected in zip(('.blend', '.glb'), locks):
        file = stem.with_suffix(ext)
        raw = file.read_bytes()
        digest = sha256(raw).hexdigest()
        assert digest == expected, file
        print(f'PASS SHA256 {file.name} {digest} ({len(raw)} bytes)')
    magic, version, length, size, kind = struct.unpack_from('<4sIII4s', raw)
    assert (magic, version, length, kind) == (b'glTF', 2, len(raw), b'JSON')
    start = 28 + size
    assert struct.unpack_from('<I4s', raw, start - 8) == (length - start, b'BIN\0')
    doc = json.loads(raw[20:start - 8])
    assert doc['buffers'] == [{'byteLength': length - start}]
    return raw[:start], doc, np.frombuffer(raw, dtype='u1', offset=start)


def accessor(doc, buf, i):
    a = doc['accessors'][i]
    v = doc['bufferViews'][a['bufferView']]
    assert 'sparse' not in a and not a.get('normalized') and v['buffer'] == 0, i
    dt = np.dtype({5121: 'u1', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']])
    width = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
    base, offset = v.get('byteOffset', 0), a.get('byteOffset', 0)
    assert v.get('byteStride', dt.itemsize * width) == dt.itemsize * width, i
    size = a['count'] * width * dt.itemsize
    assert 0 <= offset <= offset + size <= v['byteLength'] and base + v['byteLength'] <= len(buf), i
    return buf[base + offset:base + offset + size].view(dt).reshape(-1, width), base + offset


def source_rows(stem, xyz, joints, weights, names):
    """Find split rows by Y-up rest position + nonzero joint weights, not manifest IDs."""
    bpy.ops.wm.open_mainfile(filepath=str(stem.with_suffix('.blend')), load_ui=False)
    tree = KDTree(len(xyz))
    for i, p in enumerate(xyz):
        tree.insert(p, i)
    tree.balance()
    influences = [dict((names[j], float(w)) for j, w in zip(js, ws) if w > 1e-7)
                  for js, ws in zip(joints, weights)]
    rows, vertices, owners = {}, {}, defaultdict(set)
    for obj in bpy.context.scene.objects:
        if obj.type != 'MESH' or not any(c.name.startswith('07 •') for c in obj.users_collection):
            continue
        assert obj.matrix_world.is_identity, obj.name
        for v in obj.data.vertices:
            key = obj.name, v.index
            x, y, z = v.co
            w = {obj.vertex_groups[g.group].name: g.weight for g in v.groups if g.weight > 1e-7}
            vertices[key] = (tuple(v.co), w)
            rows[key] = {j for _, j, _ in tree.find_range((x, z, -y), 2e-6)
                         if w.keys() == influences[j].keys()
                         and all(abs(w[k] - influences[j][k]) <= 2e-6 for k in w)}
            assert rows[key], key
            for j in rows[key]:
                owners[j].add(key)
    assert owners.keys() == set(range(len(xyz)))
    return rows, vertices, owners


def main():
    h0, doc, control = glb(CONTROL, LOCKS[0])
    h1, d1, ankle = glb(ANKLE, LOCKS[1])
    assert h0 == h1 and doc == d1
    print(f'PASS identical {len(h0)} header/chunk-header/JSON bytes (JSON {len(h0)-28}); BIN {len(control)} bytes')
    mask = control != ankle
    assert np.count_nonzero(mask) == 1008
    allowed = np.zeros(len(control), dtype=bool)
    changed, data = {}, {}
    bounds_error = 0.
    for i in range(len(doc['accessors'])):
        a, off = accessor(doc, control, i)
        b, off1 = accessor(doc, ankle, i)
        assert off == off1
        row_bytes = a.dtype.itemsize * a.shape[1]
        local = mask[off:off + a.nbytes].reshape(-1, row_bytes)
        rows = np.flatnonzero(local.any(axis=1))
        if len(rows):
            assert {35: 96, 38: 192}.get(i) == len(rows), (i, len(rows))
            changed[i] = set(rows.tolist())
            allowed[off:off + a.nbytes] = True
            print(f'PASS accessor {i}: {len(rows)}/{len(a)} rows, {local.sum()} bytes; '
                  f'rows {rows.min()}..{rows.max()}, BIN span [{off},{off+a.nbytes})')
        for key, func in [('min', np.min), ('max', np.max)]:
            declared = doc['accessors'][i].get(key)
            if declared is not None:
                for x in (a, b):
                    err = float(np.max(np.abs(func(x, axis=0) - declared)))
                    assert err <= 1e-7, (i, key, err)
                    bounds_error = max(bounds_error, err)
        if a.dtype.kind == 'f':
            assert np.isfinite(a).all() and np.isfinite(b).all(), i
        data[i] = a, b
    assert changed.keys() == {35, 38} and changed[35] < changed[38]
    assert not np.any(mask & ~allowed)
    print(f'PASS exact mask: 1008 changed bytes confined to 35/38; {len(control)-1008} other BIN bytes identical')
    print(f'PASS all float accessors finite; declared extrema max absolute error {bounds_error:.9g} (limit 1e-7)')

    skin, = doc['skins']
    names = [doc['nodes'][j]['name'] for j in skin['joints']]
    assert len(names) == len(set(names)) == len(data[skin['inverseBindMatrices']][0]) == 31
    skin_count = triangles = 0
    sum_error = 0.
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            attrs = p['attributes']
            pos, jnt, wgt = (attrs[k] for k in ('POSITION', 'JOINTS_0', 'WEIGHTS_0'))
            assert p.get('mode', 4) == 4 and p['indices'] not in changed
            indices = data[p['indices']][0]
            n = len(data[pos][0])
            assert len(indices) % 3 == 0 and indices.min() >= 0 and indices.max() < n
            triangles += len(indices) // 3
            skin_count += n
            for j, w in zip(data[jnt], data[wgt]):
                assert len(j) == len(w) == n and j.shape == w.shape == (n, 4)
                assert j.min() >= 0 and j.max() < len(names) and np.all((w >= 0) & (w <= 1))
                error = float(np.max(np.abs(w.sum(axis=1, dtype=np.float64) - 1)))
                assert error <= 1e-6, (mesh['name'], error)
                sum_error = max(sum_error, error)
    print(f'PASS topology: {len(doc["meshes"])} meshes, {triangles} triangles, identical index bytes/in-range indices')
    print(f'PASS skin: 31 joints, {skin_count} rows per export, all joint lanes in [0,30], weights in [0,1], '
          f'max |sum-1| {sum_error:.9g} (limit 1e-6); WEIGHTS_0 and inverse binds identical')
    anim = doc['animations']
    anim_ids = {s[k] for clip in anim for s in clip['samplers'] for k in ('input', 'output')}
    assert not (anim_ids & changed.keys())
    image, = doc['images']
    view = doc['bufferViews'][image['bufferView']]
    start, size = view.get('byteOffset', 0), view['byteLength']
    png = control[start:start+size].tobytes()
    assert not mask[start:start+size].any() and png.startswith(b'\x89PNG\r\n\x1a\n')
    print('PASS animations identical: ' + ', '.join(f'{a["name"]} {len(a["channels"])} channels' for a in anim)
          + f'; {len(anim_ids)} input/output accessors; nodes, materials and textures metadata identical')
    print(f'PASS atlas: {image["name"]}, PNG {"x".join(map(str, struct.unpack_from(">II", png, 16)))}, '
          f'{size} bytes identical; SHA256 {sha256(png).hexdigest()}')

    node, = (n for n in doc['nodes'] if n.get('name') == 'Legs and trail boots')
    primitive, = doc['meshes'][node['mesh']]['primitives']
    assert node['skin'] == 0 and not ({'matrix', 'rotation', 'scale', 'translation'} & set(node))
    assert [primitive['attributes'][k] for k in ('POSITION', 'JOINTS_0', 'WEIGHTS_0')] == [35, 38, 39]
    before, after = (source_rows(stem, *(data[i][k] for i in (35, 38, 39)), names)
                     for k, stem in enumerate((CONTROL, ANKLE)))
    r0, v0, o0 = before
    r1, v1, o1 = after
    assert r0 == r1 and v0.keys() == v1.keys()
    manifest = json.loads(ANKLE.with_suffix('.json').read_text())
    assert manifest['export_diff']['changed_bytes'] == 1008
    assert {int(i): set(rows) for i, rows in manifest['export_diff']['changed_accessor_rows'].items()} == changed
    expected = set()
    fitted = {35: set(), 38: set()}
    for name, entries in manifest['changed'].items():
        prefix, _, suffix = name.partition('.001')
        assert not suffix and prefix in ('Leg • knee flex rings', 'Sock • short cream rib')
        side = 'L' if name.endswith('.001') else 'R'
        skin_ring = prefix.startswith('Leg')
        first = 96 if skin_ring else 32
        ids = [(name, i) for i in range(first, first + 16)]
        assert [entry['vertex'] for entry in entries] == list(range(first, first + 16))
        p0, p1 = (np.array([v[k][0] for k in ids]) for v in (v0, v1))
        center = (p0.max(axis=0) + p0.min(axis=0)) / 2
        prediction = center + (p0 - center) * ([.84, .86, 1.] if skin_ring else [1., 1., 1.])
        prediction[:, 2] -= .028 if skin_ring else 0
        assert np.max(np.abs(prediction - p1)) <= 2e-6
        assert np.ptp(p0[:, 2]) == np.ptp(p1[:, 2]) == 0
        assert abs(p0[0, 2] - (.680 if skin_ring else .650)) <= 2e-6
        assert abs(p1[0, 2] - (.652 if skin_ring else .650)) <= 2e-6
        group_rows = set()
        for key, entry in zip(ids, entries):
            assert r0[key] == set(entry['glb_rows'])
            assert all(o0[j] == o1[j] == {key} for j in r0[key]), key
            assert v0[key][1] == {'shin.' + side: 1.} and v1[key][1] == {'foot.' + side: 1.}
            assert all((tuple(e['position']), e['weights']) == v[key]
                       for e, v in ((entry['before'], v0), (entry['after'], v1)))
            for k, joint in enumerate(('shin.' + side, 'foot.' + side)):
                actual_j = data[38][k][sorted(r0[key])]
                actual_w = data[39][k][sorted(r0[key])]
                assert np.all(actual_j == [names.index(joint), 0, 0, 0]) and np.all(actual_w == [1, 0, 0, 0])
            group_rows.update(r0[key])
        expected.update(ids)
        fitted[38].update(group_rows)
        if skin_ring:
            fitted[35].update(group_rows)
        print(f'PASS {name} {side}: IDs {first}..{first+15} uniquely own {len(group_rows)} split rows; '
              f'z {p0[0,2]:.3f}->{p1[0,2]:.3f}; shin->foot at 100%')
    assert {k for k in v0 if v0[k] != v1[k]} == expected and len(expected) == 64
    assert fitted == changed
    boot = {j for (name, i), rows in r0.items() if name.startswith(('Boot', 'Sole')) for j in rows}
    assert boot and not (boot & changed[38])
    print(f'PASS all {len(v0)} lower-group source vertices mapped to {len(o0)} export rows in both files '
          '(position/weights tolerance 2e-6); only the 64 manifest vertices changed locally')
    print(f'PASS boot incl. soles: {len(boot)} mapped export rows unchanged; indices, normals and UVs unchanged')
    print('SKIP full Blender/source equivalence, runtime import/playback, and animated contact/coverage; byte-delta scope only')
    print('PASS exact GLB delta')


if __name__ == '__main__':
    main()
