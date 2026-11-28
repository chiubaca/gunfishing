"""Read-only GLB/Blender check for the Tideglass delivery; run with Blender 4.5+.

blender -b --factory-startup --python-exit-code 1 --python \
  assets/props/tideglass-rod/review/check_export.py -- rod.glb equipped.glb

Use --hand hand.R (or hand.L) to pin the specified attachment joint. Optional
--expected-hold is a JSON 4x4 row-major hand^-1 @ socket matrix in *glTF joint
axes* from independently approved hold data. Without it the checker checks
on-load fit/inheritance and reports the matrix, not exact artistic pose match.
Lengths are asset units. Thresholds below are checker tolerances, not budgets.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

import bpy
from mathutils import Matrix, Quaternion
import numpy as np

SOCKET, RIG, MESH = 'Rod | grip socket', 'Rod | casting rig', 'Rod and reel | skinned'
HERO = 'Angler | skeleton'
ROD = ('grip', 'flex.1', 'flex.2', 'flex.3', 'flex.4', 'crank')
ROOT = Path(__file__).resolve().parents[4]
REFERENCE = ROOT / 'assets/characters/angler-v4/export/angler-v4.glb'
XFORM = 5e-4
GEOMETRY = 2e-3
WEIGHT = 2e-4
STILL = 5e-4
MIN_TIP, MIN_CRANK, MIN_HAND = .15, .01, .02
LENGTH = (3.36, 3.72)  # ~3.54 +/- 5%; GLB Y extent in rod socket space
GLOVE_GAP, HAND_RADIUS = .15, .45
C = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]])  # GLB -> Blender
WARNINGS = []


def require(yes, label):
    if not yes:
        raise ValueError(label)


def warn(label):
    WARNINGS.append(label)
    print('WARNING', label, flush=True)


def difference(a, b):
    return float(np.max(np.abs(np.asarray(a) - np.asarray(b))))


def close(a, b, eps, label):
    err = difference(a, b)
    require(err <= eps, f'{label}: max_abs={err:.8g} > {eps:g}')
    return err


def digest(data):
    return hashlib.sha256(data).hexdigest()


def trs(node):
    if 'matrix' in node:
        return np.array(node['matrix']).reshape(4, 4).T
    x, y, z, w = node.get('rotation', (0, 0, 0, 1))
    require(abs(x*x+y*y+z*z+w*w-1) <= XFORM, f'non-unit node rotation: {node}')
    m = np.eye(4)
    m[:3, :3] = np.asarray(Quaternion((w, x, y, z)).to_matrix()) @ np.diag(node.get('scale', (1, 1, 1)))
    m[:3, 3] = node.get('translation', (0, 0, 0))
    return m


def point(m, xyz):
    return np.asarray(xyz) @ m[:3, :3].T + m[:3, 3]


def bbox(xyz):
    return np.stack([xyz.min(axis=0), xyz.max(axis=0)])


class GLB:
    def __init__(self, path):
        b = path.read_bytes()
        self.path = path
        require(len(b) >= 20 and struct.unpack_from('<4sII', b) == (b'glTF', 2, len(b)), f'{path}: invalid GLB header')
        pos, chunks = 12, {}
        while pos < len(b):
            length, kind = struct.unpack_from('<I4s', b, pos)
            require(not length % 4 and kind not in chunks and pos+8+length <= len(b), f'{path}: invalid chunk')
            chunks[kind] = b[pos+8:pos+8+length]
            pos += 8 + length
        require(list(chunks) == [b'JSON', b'BIN\0'], f'{path}: expected JSON then embedded BIN')
        self.d, self.bin = json.loads(chunks[b'JSON']), chunks[b'BIN\0']
        self.nodes = self.d['nodes']
        self.skins = self.d['skins']
        buf, = self.d['buffers']
        require('uri' not in buf and 0 <= len(self.bin)-buf['byteLength'] <= 3, 'nonembedded/invalid GLB buffer')
        self.buflen = buf['byteLength']
        require(not self.d.get('extensionsRequired'), f"unsupported required extensions: {self.d.get('extensionsRequired')}")
        self.images = []
        for i in self.d.get('images', []):
            if 'bufferView' in i:
                require('uri' not in i, 'image with both URI and bufferView')
                view = self.view(i['bufferView'])
                start = view.get('byteOffset', 0)
                data = self.bin[start:start+view['byteLength']]
                mime = i.get('mimeType')
                require((mime == 'image/png' and data.startswith(b'\x89PNG\r\n\x1a\n')) or
                        (mime == 'image/jpeg' and data.startswith(b'\xff\xd8')), f'unsupported/invalid embedded image: {i}')
                self.images.append(digest(data))
            else:
                # Blender's expected GLBs use bufferViews; reject untested encodings rather than silently pass.
                require(False, f'image is not in an embedded bufferView: {i}')
        for t in self.d.get('textures', []):
            require(0 <= t.get('source', -1) < len(self.images), f'invalid texture source: {t}')
        self.parents = {}
        for i, node in enumerate(self.nodes):
            for child in node.get('children', []):
                require(0 <= child < len(self.nodes) and child not in self.parents, f'invalid child or multiple parents: {child}')
                self.parents[child] = i
        self.locals = [trs(n) for n in self.nodes]
        require(all(np.isfinite(m).all() and abs(np.linalg.det(m)) > 1e-9 for m in self.locals), 'nonfinite/singular node matrix')
        self.roots = self.d['scenes'][self.d.get('scene', 0)]['nodes']
        self.world = self.worlds()
        require(len(self.world) == len(self.nodes), 'orphan node outside default scene')
        self.cache = {}
        print(f'GLB {path} bytes={len(b)} sha256={digest(b)} nodes={len(self.nodes)} '
              f'skins={len(self.skins)} materials={len(self.d.get("materials", []))} '
              f'embedded_images={self.images} extensions={self.d.get("extensionsUsed", [])}')

    def worlds(self, overrides=None):
        out = {}
        overrides = overrides or {}

        def visit(i, parent):
            require(0 <= i < len(self.nodes) and i not in out, f'invalid scene graph at {i}')
            out[i] = parent @ overrides.get(i, self.locals[i])
            for j in self.nodes[i].get('children', []):
                visit(j, out[i])
        for i in self.roots:
            require(i not in self.parents, f'scene root has parent: {i}')
            visit(i, np.eye(4))
        return out

    def view(self, idx):
        v = self.d['bufferViews'][idx]
        start = v.get('byteOffset', 0)
        require(v['buffer'] == 0 and 0 <= start <= start + v['byteLength'] <= self.buflen, f'bad bufferView {idx}')
        return v

    def data(self, idx):
        if idx in self.cache:
            return self.cache[idx]
        a = self.d['accessors'][idx]
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}[a['type']]
        dtype = np.dtype({5120: 'i1', 5121: 'u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}[a['componentType']])

        def read(view, offset, count, width, fmt):
            v = self.view(view)
            packed = width * fmt.itemsize
            stride = v.get('byteStride', packed)
            require(stride >= packed and count > 0 and offset >= 0 and
                    offset + (count-1)*stride + packed <= v['byteLength'], f'accessor {idx} outside view')
            return np.ndarray((count, width), fmt, self.bin, v.get('byteOffset', 0)+offset, (stride, fmt.itemsize))
        shape = (a['count'], k)
        rows = (read(a['bufferView'], a.get('byteOffset', 0), *shape, dtype)
                if 'bufferView' in a else np.zeros(shape, dtype))
        if 'sparse' in a:
            s = a['sparse']
            si, sv = s['indices'], s['values']
            ids = read(si['bufferView'], si.get('byteOffset', 0), s['count'], 1,
                       np.dtype({5121: 'u1', 5123: '<u2', 5125: '<u4'}[si['componentType']]))[:, 0]
            require(ids[-1] < shape[0] and (ids[1:] > ids[:-1]).all(), f'accessor {idx}: sparse indices invalid')
            rows = rows.copy()
            rows[ids] = read(sv['bufferView'], sv.get('byteOffset', 0), s['count'], k, dtype)
        if a.get('normalized'):
            rows = np.maximum(rows / np.iinfo(dtype).max, -1)
        require(np.isfinite(rows).all(), f'accessor {idx}: nonfinite values')
        self.cache[idx] = rows
        return rows

    def n(self, name):
        matches = [i for i, n in enumerate(self.nodes) if n.get('name') == name]
        require(len(matches) == 1, f'expected exactly one {name!r}; got {len(matches)}')
        return matches[0]

    def name(self, i):
        return self.nodes[i].get('name', f'#{i}')

    def users(self, skin):
        return {self.name(i): i for i, n in enumerate(self.nodes) if n.get('skin') == skin}

    def bind(self, skin):
        s = self.skins[skin]
        ids = s['joints']
        ibm = self.data(s['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
        require(len(ids) == len(ibm) == len(set(ids)) == len({self.name(i) for i in ids}), 'bad skin joint/IBM count')
        require(np.all(np.abs(np.linalg.det(ibm)) > 1e-9), 'singular IBM')
        close(ibm[:, 3, :], [0, 0, 0, 1], XFORM, 'affine IBM row')
        return dict(zip(ids, ibm))

    def primitives(self, i):
        n = self.nodes[i]
        m = self.d['meshes'][n['mesh']]
        targets = tuple(m.get('extras', {}).get('targetNames', ()))
        bind = self.bind(n['skin']) if 'skin' in n else {}
        for p in m['primitives']:
            a = p['attributes']
            require(p.get('mode', 4) == 4, f'{self.name(i)}: non-TRIANGLES primitive')
            xyz = self.data(a['POSITION'])
            count = len(xyz)
            require(xyz.shape == (count, 3), 'POSITION must be VEC3')
            attrs = {k: self.data(v) for k, v in a.items()}
            require(all(len(x) == count for x in attrs.values()), 'vertex attribute count mismatch')
            if 'indices' in p:
                ix = self.data(p['indices'])[:, 0]
                require(ix.dtype.kind == 'u' and ix.max() < count, f'{self.name(i)}: invalid triangle indices')
            else:
                ix = np.arange(count)
            require(len(ix) > 0 and not len(ix) % 3, 'invalid triangle count')
            weights = np.zeros((count, len(bind)))
            if bind:
                js = {v.removeprefix('JOINTS_') for v in a if v.startswith('JOINTS_')}
                ws = {v.removeprefix('WEIGHTS_') for v in a if v.startswith('WEIGHTS_')}
                require(js == ws and '0' in js, f'{self.name(i)}: incomplete joint/weight attributes')
                for suffix in sorted(js):
                    j, w = attrs[f'JOINTS_{suffix}'], attrs[f'WEIGHTS_{suffix}']
                    require(j.shape == w.shape == (count, 4) and j.dtype.kind == 'u' and j.max() < len(bind), 'invalid skin indices')
                    require(w.dtype.kind == 'f' and (w >= 0).all() and (w <= 1).all(), 'invalid skin weights')
                    np.add.at(weights, (np.arange(count)[:, None], j), w)
                close(weights.sum(axis=1), 1, WEIGHT, f'{self.name(i)} skin weight sum')
            mat = p.get('material', -1)
            require(0 <= mat < len(self.d['materials']), f'{self.name(i)}: missing material')
            material = self.d['materials'][mat]
            for _, texinfo in texture_infos(material):
                tex = texinfo['index']
                require(0 <= tex < len(self.d.get('textures', [])), f'{self.name(i)}: invalid texture index')
                uv = texinfo.get('extensions', {}).get('KHR_texture_transform', {}).get('texCoord', texinfo.get('texCoord', 0))
                require(f'TEXCOORD_{uv}' in attrs, f'{self.name(i)} missing texture UV set {uv}')
            tg = {}
            require(len(p.get('targets', [])) == len(targets) == len(set(targets)), 'morph count/names mismatch')
            for name, target in zip(targets, p.get('targets', [])):
                values = {k: self.data(v) for k, v in target.items()}
                require('POSITION' in values and all(v.shape == xyz.shape for v in values.values()), f'{name} morph layout')
                require(np.max(np.abs(values['POSITION'])) > 1e-5, f'{name}: no position deltas')
                tg[name] = values
            yield xyz, ix, weights, mat, tg

    def positions(self, i, primitives, world=None):
        world = self.world if world is None else world
        if 'skin' not in self.nodes[i]:
            return np.concatenate([point(world[i], p[0]) for p in primitives])
        bind = self.bind(self.nodes[i]['skin'])
        # glTF world-space LBS: mesh world transform cancels from the skin equation.
        return np.concatenate([sum(w[:, q, None]*point(world[j] @ ibm, xyz)
                                   for q, (j, ibm) in enumerate(bind.items()) if w[:, q].any())
                               for xyz, _, w, _, _ in primitives])


def texture_infos(tree, path=()):
    if isinstance(tree, dict):
        for k, v in tree.items():
            if k.lower().endswith('texture') and isinstance(v, dict) and 'index' in v:
                yield path + (k,), v
            else:
                yield from texture_infos(v, path+(k,))


def material_info(g, idx):
    mat = json.loads(json.dumps(g.d['materials'][idx]))
    for _, info in list(texture_infos(mat)):
        tex = g.d['textures'][info['index']]
        info['index'] = 'embedded'
        info['sampler'] = (g.d['samplers'][tex['sampler']] if 'sampler' in tex else {})
    # Exclude image hashes here; report a possible repack separately.
    return mat


def images_used(g, primitives):
    return {g.images[g.d['textures'][t['index']]['source']] for p in primitives
            for _, t in texture_infos(g.d['materials'][p[3]])}


def rig(g, name, mesh):
    r, i = g.n(name), g.n(mesh)
    skin = g.nodes[i]['skin']
    joints = g.bind(skin)
    byname = {g.name(j): j for j in joints}
    for j in joints:
        require(g.parents.get(j) in joints or g.parents.get(j) == r, f'broken joint hierarchy: {g.name(j)}')
    return r, i, skin, joints, byname


def rest_compare(g, a, ref, b, label, compare_nodes=False):
    r, _, _, bind, ids = a
    rr, _, _, rb, ri = b
    require(ids.keys() == ri.keys(), f'{label}: joint names differ')
    worst, worst_nodes = 0, 0
    for name, j in ids.items():
        k = ri[name]
        p, q = g.parents[j], ref.parents[k]
        require((p == r and q == rr) or (p in bind and q in rb and g.name(p) == ref.name(q)), f'{label} {name}: joint parent mismatch')
        if p in bind:
            worst = max(worst, close(bind[p] @ np.linalg.inv(bind[j]), rb[q] @ np.linalg.inv(rb[k]), XFORM, f'{label} {name} parent-relative IBM rest'))
        if compare_nodes:
            worst_nodes = max(worst_nodes, close(g.locals[j], ref.locals[k], XFORM, f'{label} {name} default joint local'))
    print(f'REST {label}: joints={len(ids)} relative_IBM_max_abs={worst:.8g} '
          f'joint_local_max_abs={worst_nodes:.8g}' if compare_nodes else
          f'REST {label}: joints={len(ids)} relative_IBM_max_abs={worst:.8g} (default posed nodes checked separately)')


def triangles(p):
    return sum(len(x[1])//3 for x in p)


def geometry_report(g, i, p, label, xyz):
    source = np.concatenate([x[0] for x in p])
    zero = 0
    for base, ix, *_ in p:
        a, b, c = base[ix].reshape(-1, 3, 3).transpose(1, 0, 2)
        zero += np.count_nonzero(np.linalg.norm(np.cross(b-a, c-a), axis=1) <= 1e-10)
    names = Counter()
    for _, ix, _, mat, _ in p:
        names[g.d['materials'][mat]['name']] += len(ix)//3
    groups = list(g.bind(g.nodes[i]['skin'])) if 'skin' in g.nodes[i] else []
    w = np.concatenate([x[2] for x in p])
    werr = difference(w.sum(axis=1), 1) if groups else 0
    counts = {g.name(j): int(np.count_nonzero(w[:, k] > 0)) for k, j in enumerate(groups)}
    print(f'GEOMETRY {label}: triangles={triangles(p)} vertices={len(source)} material_triangles={dict(names)} '
          f'weight_sum_max_abs={werr:.8g} joint_nonzero_vertices={counts} world_bbox={bbox(xyz).tolist()}')
    if zero:
        warn(f'{label}: {zero} triangles with cross-product magnitude <= 1e-10')
    return set(names)


def rigid_distance(before, after):
    return np.linalg.norm(after-before, axis=1)


def rotation(axis, rad):
    return np.array(Quaternion(axis, rad).to_matrix().to_4x4())


def rod_raw(g, ref, refrod, label):
    r, i, skin, _, ids = info = rig(g, RIG, MESH)
    s = g.n(SOCKET)
    require(g.parents.get(i) == r and g.parents.get(r) == s and g.users(skin) == {MESH: i}, f'{label}: wrong rod socket/rig/mesh/skin hierarchy')
    close(g.locals[r], np.eye(4), XFORM, label+' socket-to-rig')
    close(g.locals[i], np.eye(4), XFORM, label+' rig-to-mesh')
    rest_compare(g, info, ref, refrod, label+' rod', compare_nodes=True)
    joint_frame = np.linalg.inv(g.world[s])
    close(joint_frame @ g.world[ids['grip']], ref.locals[refrod[4]['grip']], XFORM, label+' grip matrix in socket')
    p = list(g.primitives(i))
    world = g.positions(i, p)
    xyz = point(joint_frame, world)
    names = geometry_report(g, i, p, label+' rod', world)
    print(f'ROD {label} socket_bbox={bbox(xyz).tolist()}')
    box = bbox(xyz)
    require(LENGTH[0] <= np.ptp(box[:, 1]) <= LENGTH[1] and -.40 <= box[0, 1] <= -.20 and box[1, 1] >= 3.1 and
            max(np.ptp(box[:, 0]), np.ptp(box[:, 2])) < .75, f'{label}: invalid socket-local rod scale/up/pivot')
    crank_local = joint_frame @ g.world[ids['crank']]
    require(crank_local[0, 3] > 0 and abs(crank_local[2, 1]) > .999, f'{label}: crank not on +X / Blender Y axle')
    require(len(names) >= 4 or images_used(g, p), f'{label}: expected distinct material groups or an embedded painted atlas')
    material_ids = {x[3] for x in p}
    print('ROD MATERIALS', label, [g.d['materials'][m] for m in sorted(material_ids)])
    w = np.concatenate([x[2] for x in p])
    cols = {g.name(j): k for k, j in enumerate(g.bind(skin))}
    require(all((w[:, k] > 0).any() for k in cols.values()), f'{label}: unused rod bone')
    grip = (w[:, cols['grip']] >= 1-WEIGHT) & (xyz[:, 1] <= .11)
    tip = (xyz[:, 1] >= box[1, 1]-.12) & (w[:, cols['flex.4']] > .5)
    crank = w[:, cols['crank']] > 0
    require(grip.any() and tip.any() and crank.any() and np.all(w[crank, cols['crank']] >= 1-WEIGHT), f'{label}: grip/tip/crank assignment invalid')
    require(xyz[crank, 0].mean() > 0, f'{label}: crank geometry not on +X reel side')
    for moving, axis, rad, stable, minimum in [('flex.1', (0, 0, 1), .36, grip | crank, MIN_TIP),
                                                ('crank', (0, 1, 0), .70, ~crank, MIN_CRANK)]:
        j = ids[moving]
        moved = g.positions(i, p, g.worlds({j: g.locals[j] @ rotation(axis, rad)}))
        d = rigid_distance(world, moved)
        actual = d[tip if moving == 'flex.1' else crank].max()
        spill = d[stable].max()
        print(f'GLTF POSE {label} {moving} radians={rad} moving_max={actual:.8g} stable_max={spill:.8g} '
              f'grip_vertices={grip.sum()} tip_vertices={tip.sum()} crank_vertices={crank.sum()}')
        require(actual >= minimum and spill <= STILL, f'{label}: {moving} articulation violates moving/still limits')
    return r, i, s, p, world, xyz


def match_payload(a, b, eps, label):
    """Allow material indexing and JSON numeric serialization differences."""
    if isinstance(a, dict) and isinstance(b, dict):
        require(a.keys() == b.keys(), f'{label}: keys differ ({a.keys()} != {b.keys()})')
        for k in a:
            match_payload(a[k], b[k], eps, f'{label}.{k}')
    elif isinstance(a, list) and isinstance(b, list):
        require(len(a) == len(b), f'{label}: list length mismatch')
        for k, (x, y) in enumerate(zip(a, b)):
            match_payload(x, y, eps, f'{label}[{k}]')
    elif type(a) in (int, float) and type(b) in (int, float):
        close(a, b, eps, label)
    else:
        require(a == b, f'{label}: {a!r} != {b!r}')


def skin_payload(g, index, prim, frame=None):
    # Validate by corner rather than raw accessor index. This allows glTF exporter
    # reindexing, seam splitting, and a different joint-table order.
    xyz, ix, w, _, tg = prim
    bind = g.bind(g.nodes[index]['skin'])
    order = sorted(range(len(bind)), key=lambda j: g.name(list(bind)[j]))
    if frame is None:
        roots = [m for j, m in bind.items() if g.parents[j] not in bind]
        frame, = roots
    xyz = point(frame, xyz)
    delta = [v @ frame[:3, :3].T for name in sorted(tg) for kind, v in sorted(tg[name].items()) if kind == 'POSITION']
    attrs = np.column_stack([w[:, order], *delta])
    return xyz[ix], attrs[ix]


def match_corners(a, b, label):
    (ax, aw), (bx, bw) = a, b
    require(ax.shape == bx.shape and aw.shape == bw.shape, f'{label}: triangle corner/attribute counts differ')
    if difference(ax, bx) <= GEOMETRY and difference(aw, bw) <= WEIGHT:
        return
    # If vertex/corner orders differ, compare attributes at matching coordinates.
    # Triangle counts are exact; this fallback checks corner payloads, not face connectivity.
    from mathutils.kdtree import KDTree
    for px, pw, qx, qw in ((ax, aw, bx, bw), (bx, bw, ax, aw)):
        coords, ix = np.unique(np.column_stack([qx, qw]), axis=0, return_index=True)
        tree = KDTree(len(coords))
        for k in ix:
            tree.insert(qx[k], int(k))
        tree.balance()
        todo = np.unique(np.column_stack([px, pw]), axis=0, return_index=True)[1]
        for k in todo:
            require(any(difference(pw[k], qw[j]) <= WEIGHT for _, j, _ in tree.find_range(px[k], GEOMETRY)),
                    f'{label}: missing matching corner/weights/morph deltas at {px[k].tolist()}')
    print(f'CHECK {label}: reindexed corners matched (connectivity not compared in fallback)')


def match_mesh(g, i, p, ref, j, q, label, rod_positions=None):
    def bymat(graph, prims):
        out = {}
        for v in prims:
            name = graph.d['materials'][v[3]]['name']
            require(name not in out, f'{label}: repeated material primitive {name}')
            out[name] = v
        return out
    a, b = bymat(g, p), bymat(ref, q)
    require(a.keys() == b.keys(), f'{label}: used material slots differ: {a.keys()} != {b.keys()}')
    for name, v in a.items():
        u = b[name]
        require(v[4].keys() == u[4].keys(), f'{label}: morph target names differ')
        match_payload(material_info(g, v[3]), material_info(ref, u[3]), XFORM, f'{label} {name} material')
        if rod_positions:
            # Use default socket-space (already skinned) XYZ for rod; mesh-space
            # coordinates/IBMs can legitimately bake different placement transforms.
            def rod_corners(graph, index, prim, sx):
                x = point(np.linalg.inv(graph.world[sx]), graph.positions(index, [prim]))
                return x[prim[1]], skin_payload(graph, index, prim)[1]
            pa = rod_corners(g, i, v, rod_positions[0])
            pb = rod_corners(ref, j, u, rod_positions[1])
        else:
            pa, pb = skin_payload(g, i, v), skin_payload(ref, j, u)
        match_corners(pa, pb, f'{label} {name}')


def static_animation(g, equipped):
    actions = g.d.get('animations', [])
    require(equipped or not actions, 'standalone unexpectedly has animation')
    require(len(actions) <= 1, 'only one optional static hold action is applicable')
    for a in actions:
        duration = 0
        for ch in a['channels']:
            s = a['samplers'][ch['sampler']]
            t = g.data(s['input'])[:, 0]
            d = g.data(s['output'])
            interp = s.get('interpolation', 'LINEAR')
            i, path = ch['target']['node'], ch['target']['path']
            require(path in {'translation', 'rotation', 'scale', 'weights'} and interp in {'STEP', 'LINEAR', 'CUBICSPLINE'}, 'unexpected animation channel/interpolation')
            require(t[0] >= 0 and (np.diff(t) > 0).all(), 'invalid animation time track')
            duration = max(duration, t[-1])
            n = g.nodes[i]
            defaults = {'rotation': [0, 0, 0, 1], 'translation': [0, 0, 0], 'scale': [1, 1, 1]}
            if path == 'weights':
                m = g.d['meshes'][n['mesh']]
                default = n.get('weights', m.get('weights', [0]*len(m['primitives'][0]['targets'])))
            else:
                require('matrix' not in n, 'animated TRS must not use node.matrix')
                default = n.get(path, defaults[path])
            d = d.reshape(len(t), 3 if interp == 'CUBICSPLINE' else 1, len(default))
            if interp == 'CUBICSPLINE':
                close(d[:, (0, 2), :], 0, XFORM, 'non-static hold cubic tangents')
                d = d[:, 1, :]
            else:
                d = d[:, 0, :]
            if path == 'rotation':
                close(np.linalg.norm(d, axis=1), 1, XFORM, 'hold quaternion unit length')
                d = np.where((d @ default)[:, None] < 0, -d, d)
            close(d, default, XFORM, f'hold channel {g.name(i)}.{path} differs from default GLB pose or is non-static')
        print(f'ANIMATION optional static hold: {a.get("name")} channels={len(a["channels"])} last_time={duration:.6g}s; same as on-load defaults')
    if not actions:
        print('ANIMATION not applicable (no clip): default nodes provide pose')


def equipped_raw(g, ref, rod, stand, stand_rod, args):
    _, i, s, p, world, _ = rod
    _, j, ss, q, _, _ = stand_rod
    match_mesh(g, i, p, stand, j, q, 'standalone/equipped rod', (s, ss))
    require(images_used(g, p) == images_used(stand, q), 'equipped rod embedded image payload differs from standalone')
    real, orig = rig(g, HERO, 'Glove.R'), rig(ref, HERO, 'Glove.R')
    rest_compare(g, real, ref, orig, 'hero')
    # Root IBM relative comparison is not meaningful across arbitrary mesh-space
    # baking. Root-local mesh payloads and world bounds below catch drift.
    r, _, skin, _, joints = real
    rr, _, oldskin, _, oldjoints = orig
    users, oldusers = g.users(skin), ref.users(oldskin)
    require(users.keys() == oldusers.keys(), 'hero skin mesh users differ')
    xyz, orig_xyz, allp, refp = {}, {}, [], []
    for name, n in users.items():
        o = oldusers[name]
        pa, pb = list(g.primitives(n)), list(ref.primitives(o))
        match_mesh(g, n, pa, ref, o, pb, name)
        xyz[name] = g.positions(n, pa)
        orig_xyz[name] = ref.positions(o, pb)
        allp.extend(pa)
        refp.extend(pb)
    hero_atlas, orig_atlas = images_used(g, allp), images_used(ref, refp)
    require(hero_atlas and len(hero_atlas) == len(orig_atlas), 'hero must retain its embedded atlas')
    if hero_atlas != orig_atlas:
        warn(f'hero atlas encoded hash differs from V4; pixel equivalence not tested: {hero_atlas} vs {orig_atlas}')
    require(len(g.skins) == 2, 'equipped must have exactly two distinct skins')
    net = 'Back net | complete'
    meshes = [g.name(k) for k, n in enumerate(g.nodes) if 'mesh' in n]
    require(set(meshes) <= (set(users) | {MESH, net}) and len(set(meshes)) == len(meshes), f'unexpected or duplicate equipped meshes: {meshes}')
    if net in meshes:
        ni, ns = g.n(net), g.n('Net | grip socket')
        require(g.parents[ni] == ns and g.parents[ns] == joints['chest'], 'equipped V4 net attachment changed')
        pn = list(g.primitives(ni))
        require(triangles(pn) == triangles(list(ref.primitives(ref.n(net)))), 'V4 net triangles changed')
        geometry_report(g, ni, pn, 'equipped net', g.positions(ni, pn))
    else:
        print('CHECK V4 net not included (not required for rod/hero skin contract)')
    hero_box, old_box = bbox(np.concatenate(list(xyz.values()))), bbox(np.concatenate(list(orig_xyz.values())))
    h, old_h = np.ptp(hero_box[:, 1]), np.ptp(old_box[:, 1])
    require(.9 <= h / old_h <= 1.1 and abs(hero_box[0, 1]-old_box[0, 1]) <= .15, 'hero height or floor alignment changed')
    print(f'HERO skinned_meshes={len(users)} triangles={triangles(allp)} vs_V4={triangles(refp)} '
          f'vertices={sum(len(p[0]) for p in allp)} weight_sum_max_abs={max(difference(x[2].sum(axis=1), 1) for x in allp):.8g} '
          f'height={h:.8g} V4_height={old_h:.8g} world_bbox={hero_box.tolist()} '
          f'morphs={sorted({m for x in allp for m in x[4]})} atlas_hashes={sorted(hero_atlas)}')
    chain, index = [], s
    while index in g.parents:
        index = g.parents[index]
        chain.append(index)
    hand = next((x for x in chain if x in (joints['hand.R'], joints['hand.L'])), None)
    require(hand is not None, 'rod socket is not a descendant of a hero hand joint')
    name = g.name(hand)
    require(args.hand is None or name == args.hand, f'wrong hand: {name} != {args.hand}')
    require(all(k not in joints.values() and 'mesh' not in g.nodes[k] for k in chain[:chain.index(hand)]), 'unexpected bone or mesh between socket and hand')
    rel = np.linalg.inv(g.world[hand]) @ g.world[s]
    close(rel[:3, :3].T @ rel[:3, :3], np.eye(3), XFORM, 'hand-to-socket has scale/shear')
    close(np.linalg.det(rel[:3, :3]), 1, XFORM, 'hand-to-socket handedness')
    close(g.world[s][:3, :3].T @ g.world[s][:3, :3], np.eye(3), XFORM, 'equipped socket world scale/shear')
    palm = np.linalg.norm(rel[:3, 3])
    glove = 'Glove.' + name[-1]
    gap = rigid_distance(xyz[glove], g.world[s][:3, 3]).min()
    print(f'ATTACHMENT ancestry={[g.name(k) for k in chain]} joint_relative={rel.tolist()} joint_distance={palm:.8g} '
          f'nearest_glove_vertex={gap:.8g} up_axis_world={g.world[s][:3, 1].tolist()}')
    require(palm <= HAND_RADIUS and gap <= GLOVE_GAP, 'rod not near attached palm/glove')
    if args.expected_hold:
        expected = np.asarray(json.loads(args.expected_hold.read_text()))
        require(expected.shape == (4, 4), 'expected hold must be 4x4')
        print(f'EXPECTED HOLD max_abs={close(rel, expected, XFORM, "approved hand-relative hold"):.8g}')
    else:
        warn('no approved --expected-hold fixture; exact artistic hand-relative transform not compared')
    new = point(np.linalg.inv(g.world[r]), g.world[hand][:3, 3])
    old = point(np.linalg.inv(ref.world[rr]), ref.world[oldjoints[name]][:3, 3])
    departure = np.linalg.norm(new-old)
    print(f'HOLD default on-load hand offset from V4 T-pose={departure:.8g}')
    require(departure >= .20, 'attached hand default position still resembles V4 T-pose (offset < 0.20)')
    w = g.worlds({hand: g.locals[hand] @ rotation((1, 0, 0), .35)})
    err = close(np.linalg.inv(w[hand]) @ w[s], rel, XFORM, 'posed hand-to-socket inheritance')
    moved = g.positions(i, p, w)
    drift = close(moved, point(w[hand] @ np.linalg.inv(g.world[hand]), world), GEOMETRY, 'posed hand full rod geometry inheritance')
    delta = rigid_distance(moved, world).max()
    print(f'GLTF HAND POSE {name} radians=.35 relative_max_abs={err:.8g} rod_inheritance_max_abs={drift:.8g} rod_moved_max={delta:.8g}')
    require(delta >= MIN_HAND, 'rod geometry did not move with hand')
    return name, xyz


def evaluated(o):
    bpy.context.view_layer.update()
    ob = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
    co = np.empty(len(ob.data.vertices)*3, dtype=np.float32)
    ob.data.vertices.foreach_get('co', co)
    return point(np.array(ob.matrix_world), co.reshape(-1, 3))


def blender_check(g, raw, hand=None, hero_xyz=None):
    _, _, s, p, world, _ = raw
    bpy.ops.wm.read_factory_settings(use_empty=True)
    require('FINISHED' in bpy.ops.import_scene.gltf(filepath=str(g.path)), f'Blender failed to import {g.path}')
    objects = bpy.context.scene.objects
    r, o, socket = (objects[n] for n in (RIG, MESH, SOCKET))
    require(r.type == 'ARMATURE' and o.type == 'MESH' and socket.type == 'EMPTY', 'Blender imported unexpected object types')
    require(r.parent == socket and set(r.data.bones.keys()) == set(ROD) and
            any(m.type == 'ARMATURE' and m.object == r for m in o.modifiers), 'Blender rod hierarchy/skin import mismatch')
    require(sum(len(f.vertices)-2 for f in o.data.polygons) == triangles(p), 'Blender rod triangle mismatch')
    before = evaluated(o)
    expected = bbox(point(C, world))
    box_err = close(bbox(before), expected, GEOMETRY, 'default GLB CPU skin vs Blender rod bounds')
    sock_err = close(np.array(socket.matrix_world), C @ g.world[s] @ C.T, GEOMETRY, 'default GLB vs Blender socket world transform')
    images = [(x.name, tuple(x.size), x.packed_file is not None) for x in bpy.data.images if x.source not in {'GENERATED', 'VIEWER'}]
    require((not g.images or images) and all(w > 0 and h > 0 and packed for _, (w, h), packed in images), f'Blender image decode/packing failure: {images}')
    print(f'BLENDER IMPORT {g.path.name} rod_vertices={len(before)} world_bounds_max_abs={box_err:.8g} '
          f'socket_world_max_abs={sock_err:.8g} packed_images={images}')
    toe = point(np.linalg.inv(np.asarray(socket.matrix_world)), before)
    weights = {name: o.vertex_groups[name].index for name in ROD}
    crank = np.array([any(x.group == weights['crank'] and x.weight > 0 for x in v.groups) for v in o.data.vertices])
    grip, tip = (toe[:, 2] <= .11) & ~crank, toe[:, 2] >= toe[:, 2].max()-.12
    flex, cb = r.pose.bones['flex.1'], r.pose.bones['crank']
    for bone, axis, rad, mask, stable, minimum in [(flex, (1, 0, 0), .36, tip, grip | crank, MIN_TIP),
                                                   (cb, (0, 1, 0), .70, crank, ~crank, MIN_CRANK)]:
        start = bone.matrix_basis.copy()
        bone.matrix_basis = start @ Quaternion(axis, rad).to_matrix().to_4x4()
        d = rigid_distance(evaluated(o), before)
        bone.matrix_basis = start
        moved, spill = d[mask].max(), d[stable].max()
        print(f'BLENDER POSE {bone.name} radians={rad} moving_max={moved:.8g} stable_max={spill:.8g}')
        require(moved >= minimum and spill <= STILL, f'Blender {bone.name} pose did not isolate motion')
    if hand is not None:
        hero = objects[HERO]
        require(set(hero.data.bones.keys()) == {g.name(k) for k in g.bind(g.nodes[g.n('Glove.R')]['skin'])}, 'Blender hero bone mismatch')
        bone = hero.pose.bones[hand]
        anchor = socket
        while anchor.parent is not None and anchor.parent_type != 'BONE':
            anchor = anchor.parent
        require(anchor.parent == hero and anchor.parent_type == 'BONE' and anchor.parent_bone == hand, 'Blender did not import hand bone parenting')
        bound_err = 0
        for name, xyz in hero_xyz.items():
            ob = objects[name]
            require(any(m.type == 'ARMATURE' and m.object == hero for m in ob.modifiers), f'Blender hero skin missing: {name}')
            bound_err = max(bound_err, close(bbox(evaluated(ob)), bbox(point(C, xyz)), GEOMETRY, f'GLB on-load vs Blender evaluated hero bounds: {name}'))
        exp = objects['Expression • relaxed smile']
        shape_keys = exp.data.shape_keys.key_blocks
        for name in ('Reel effort', 'Victory grin'):
            sk = shape_keys[name]
            v0, prev = evaluated(exp), sk.value
            sk.value = 1 if prev < .5 else 0
            d = rigid_distance(evaluated(exp), v0).max()
            sk.value = prev
            print(f'BLENDER MORPH {name!r} moving_max={d:.8g}')
            require(d > .001, f'unresponsive expression morph: {name}')
        def hand_world():
            bpy.context.view_layer.update()
            return np.array(hero.matrix_world @ bone.matrix)
        base, start = hand_world(), bone.matrix_basis.copy()
        rel = np.linalg.inv(base) @ np.asarray(socket.matrix_world)
        bone.matrix_basis = start @ Quaternion((1, 0, 0), .35).to_matrix().to_4x4()
        moved = evaluated(o)
        new = hand_world()
        err = close(np.linalg.inv(new) @ np.asarray(socket.matrix_world), rel, XFORM, 'Blender hand-relative socket invariance')
        shape_err = close(moved, point(new @ np.linalg.inv(base), before), GEOMETRY, 'Blender hand inheritance of rod skin')
        bone.matrix_basis = start
        delta = rigid_distance(moved, before).max()
        print(f'BLENDER HAND POSE {hand} hero_default_bounds_max_abs={bound_err:.8g} relative_max_abs={err:.8g} '
              f'rod_inheritance_max_abs={shape_err:.8g} rod_moved_max={delta:.8g}')
        require(delta >= MIN_HAND, 'Blender rod did not follow hand')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('standalone', type=Path)
    ap.add_argument('equipped', type=Path)
    ap.add_argument('--hand', choices=['hand.R', 'hand.L'])
    ap.add_argument('--expected-hold', type=Path, metavar='MATRIX_JSON')
    args = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    print(f'THRESHOLDS matrix={XFORM:g} geometry={GEOMETRY:g} weight_sum={WEIGHT:g} still={STILL:g} '
          f'flex_tip_min={MIN_TIP:g} crank_min={MIN_CRANK:g} hand_motion_min={MIN_HAND:g} rod_length={LENGTH} '
          f'palm_radius={HAND_RADIUS:g} glove_gap={GLOVE_GAP:g}')
    ref = GLB(REFERENCE)
    rr = rig(ref, RIG, MESH)
    a, b = GLB(args.standalone.resolve()), GLB(args.equipped.resolve())
    require(len(a.skins) == 1 and a.roots == [a.n(SOCKET)] and len(a.nodes) == 9 and sum('mesh' in n for n in a.nodes) == 1,
            'standalone must have sole root socket, one mesh/skin and six joints')
    close(a.world[a.n(SOCKET)], np.eye(4), XFORM, 'standalone socket origin and axes')
    static_animation(a, False)
    static_animation(b, True)
    ar, br = rod_raw(a, ref, rr, 'standalone'), rod_raw(b, ref, rr, 'equipped')
    hand, xyz = equipped_raw(b, ref, br, a, ar, args)
    blender_check(a, ar)
    blender_check(b, br, hand, xyz)
    print(f'PASS Tideglass GLB export checks; warnings={len(WARNINGS)}. '
          'Manual: palette, silhouettes/reel sides, no loose hooks/line, and fishing-ready pose/clipping.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, IndexError, TypeError, struct.error, RuntimeError) as exc:
        print(f'FAIL {exc}', flush=True)
        raise
