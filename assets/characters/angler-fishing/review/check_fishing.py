"""Read-only equipped fishing GLB validation (Blender 4.5+).

blender -b --factory-startup --python-exit-code 1 --python \
  assets/characters/angler-fishing/review/check_fishing.py -- candidate.glb

Use --static-fixture to exercise the accepted loadout, without requiring clips.
Without that flag, the static loadout must fail the three-clip gate. Optional
--seconds CAST REEL PULL checks exact agreed durations (one millisecond tolerance).
Motion thresholds below are review gates, not numbers specified by the brief.
"""
import argparse
from collections import Counter
import math
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / 'props/tideglass-rod/review'))
from check_export import (GLB, C, HERO, RIG, MESH, SOCKET, XFORM, GEOMETRY, WEIGHT,
                          bbox, close, difference, evaluated, point, require, rig,
                          texture_infos, trs)

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

NAMES = ('Cast', 'Reel', 'Pull')
REF = Path(__file__).resolve().parents[3] / 'props/tideglass-rod/export/angler-tideglass-equipped.glb'
HZ = 120
TOL = dict(boot_xz=.025, sole_y=.020, ready_hand=.16, ready_deg=25,
           hand_travel=.06, flex_deg=2, bend=.12, cast_forward=.25,
           cast_swing_deg=35, cast_rebound=.045, pull_lift=.30, pull_sustain=.14,
           pull_distinct_deg=20, contact=.055, contact_center=.085,
           winding_deg=5, crank_axis_deg=2, hand_circle_rms=.045,
           seam_pos=.008, seam_deg=2, seam_speed=.35,
           seam_angular_deg_s=95, still=5e-4, knob_penetration=GEOMETRY)


def output(label, **values):
    print(label, ' '.join(f'{k}={v:.7g}' if isinstance(v, (float, np.floating)) else f'{k}={v}'
                          for k, v in values.items()), flush=True)


def norm(v):
    return np.linalg.norm(v, axis=-1)


def angle(a, b):
    return np.degrees(np.arccos(np.clip(np.sum(a*b, axis=-1)/(norm(a)*norm(b)), -1, 1)))


def matrix_angle(a, b):
    rel = np.swapaxes(a, -1, -2) @ b
    # atan2 is well-conditioned for near-identity matrices and tiny scale roundoff.
    s = np.stack([rel[..., 2, 1]-rel[..., 1, 2], rel[..., 0, 2]-rel[..., 2, 0],
                  rel[..., 1, 0]-rel[..., 0, 1]], axis=-1)
    return np.degrees(np.arctan2(norm(s), np.trace(rel, axis1=-2, axis2=-1)-1))


def name_parent(g, i):
    return g.name(g.parents[i]) if i in g.parents else None


def textures(g, idx):
    from copy import deepcopy
    m = deepcopy(g.d['materials'][idx])
    for _, info in list(texture_infos(m)):
        tex = g.d['textures'][info['index']]
        info['index'] = g.images[tex['source']]
        info['sampler'] = g.d['samplers'][tex['sampler']] if 'sampler' in tex else {}
    return m


def same_json(a, b, label):
    if isinstance(a, dict) and isinstance(b, dict):
        require(a.keys() == b.keys(), f'{label}: JSON keys changed')
        for k in a:
            same_json(a[k], b[k], f'{label}.{k}')
    elif isinstance(a, (tuple, list)) and isinstance(b, (tuple, list)):
        require(len(a) == len(b), f'{label}: sequence length changed')
        for j, (x, y) in enumerate(zip(a, b)):
            same_json(x, y, f'{label}[{j}]')
    elif type(a) in (int, float) and type(b) in (int, float):
        close(a, b, XFORM, label)
    else:
        require(a == b, f'{label}: changed ({a!r} != {b!r})')


def primitive_payload(g, i):
    """Corner arrays, including rendered UV/normal data and named skin weights."""
    m = g.d['meshes'][g.nodes[i]['mesh']]
    bind = g.bind(g.nodes[i]['skin'])
    order = sorted(range(len(bind)), key=lambda k: g.name(list(bind)[k]))
    out = {}
    for raw, (xyz, ix, weights, mat, targets) in zip(m['primitives'], g.primitives(i)):
        data = {k: g.data(a)[ix] for k, a in raw['attributes'].items()
                if not k.startswith(('JOINTS_', 'WEIGHTS_'))}
        data['WEIGHTS'] = weights[:, order][ix]
        data.update({f'morph/{n}/{k}': v[ix] for n, tg in targets.items() for k, v in tg.items()})
        name = g.d['materials'][mat]['name']
        require(name not in out, f'{g.name(i)}: repeated material primitive {name}')
        out[name] = (data, mat, len(xyz))
    return out


def corner_match(a, b, limits, label):
    """Exact topology by ordered corners, or cyclically permuted/sorted triangles."""
    a, b = (np.column_stack([d[k] for k in sorted(d)]) for d in (a, b))
    require(a.shape == b.shape, f'{label}: triangle/corner counts changed')
    if np.all(np.abs(a-b) <= limits):
        return float(np.max(np.abs(a-b))), False
    from mathutils.kdtree import KDTree
    # Match oriented triangles with attributes, not independent unordered vertices.
    tri_a, tri_b = (d.reshape(-1, 3, d.shape[1]) for d in (a, b))
    tree = KDTree(len(tri_b))
    for j, p in enumerate(tri_b[:, :, :3].mean(axis=1)):
        tree.insert(p, j)
    tree.balance()
    matched = set()
    worst = 0.
    for tri in tri_a:
        hit = None
        for _, j, _ in tree.find_range(tri[:, :3].mean(axis=0), GEOMETRY*1.75):
            if j in matched:
                continue
            for rolled in (tri_b[j], np.roll(tri_b[j], 1, axis=0), np.roll(tri_b[j], 2, axis=0)):
                delta = np.abs(tri-rolled)
                if np.all(delta <= limits):
                    hit = j
                    worst = max(worst, float(delta.max()))
                    break
            if hit is not None:
                break
        require(hit is not None, f'{label}: triangle geometry/topology/attributes changed near {tri[:, :3].mean(axis=0)}')
        matched.add(hit)
    return worst, True


def contract(g, ref):
    maps = [{x.name(i): i for i in range(len(x.nodes))} for x in (g, ref)]
    ids, refids = maps
    require(len(ids) == len(g.nodes) and ids.keys() == refids.keys(), 'scene node names/count changed')
    require(len(g.skins) == len(ref.skins) == 2, 'expected exactly two skins')
    require(Counter(g.images) == Counter(ref.images), 'embedded image count or encoded payload changed')
    require(len(g.d['materials']) == len(ref.d['materials']) and
            len(g.d['meshes']) == len(ref.d['meshes']) and
            len(g.d.get('textures', [])) == len(ref.d.get('textures', [])) and
            set(g.d.get('extensionsUsed', [])) == set(ref.d.get('extensionsUsed', [])),
            'material/mesh/texture count or extension contract changed')
    hero = rig(g, HERO, 'Glove.R')[3]
    rod = rig(g, RIG, MESH)[3]
    # Limb rotations can differ in default/ready pose; no other default scale,
    # orientation, hierarchy, mesh binding or per-node content change is allowed.
    animated = (set(hero) | set(rod)) - {ids['root'], ids['grip']}
    peaks = Counter()
    counts = Counter()
    morphs = set()
    for name, i in ids.items():
        j = refids[name]
        n, r = g.nodes[i], ref.nodes[j]
        require(name_parent(g, i) == name_parent(ref, j), f'{name}: changed parent')
        require(('mesh' in n) == ('mesh' in r) and ('skin' in n) == ('skin' in r), f'{name}: mesh/skin presence changed')
        if i in animated:
            peaks['default_scale'] = max(peaks['default_scale'], close(norm(g.locals[i][:3,:3].T),
                      norm(ref.locals[j][:3,:3].T), XFORM, f'{name} default scale'))
        else:
            peaks['fixed_matrix'] = max(peaks['fixed_matrix'], close(g.locals[i], ref.locals[j], XFORM, f'{name} fixed default transform'))
        if 'mesh' not in n:
            continue
        counts['meshes'] += 1
        ga, ra = ({x.name(k): v for k, v in x.bind(z['skin']).items()} for x, z in ((g,n),(ref,r)))
        require(ga.keys() == ra.keys(), f'{name}: skin joint names changed')
        # An equipped skinned mesh may be baked into a new mesh-space frame
        # by Blender glTF export. Require ONE proper rigid change of basis that
        # simultaneously reconciles every IBM and all geometric attributes.
        # The hero still retains its exact reference mesh coordinate basis.
        basis = np.linalg.inv(ga['grip']) @ ra['grip'] if name == MESH else np.eye(4)
        linear = basis[:3,:3]
        close(linear.T @ linear, np.eye(3), XFORM, f'{name} mesh-basis orthogonality')
        close(np.linalg.det(linear), 1, XFORM, f'{name} mesh-basis handedness')
        close(basis[3], [0,0,0,1], XFORM, f'{name} mesh-basis homogeneous row')
        for bone in ga:
            peaks['IBM'] = max(peaks['IBM'], close(ga[bone] @ basis, ra[bone], XFORM, f'{name}/{bone} inverse bind after mesh-basis reconciliation'))
        if name == MESH:
            output('ROD mesh basis', raw_IBM_max=max(difference(ga[k],ra[k]) for k in ga),
                   affine_delta=difference(basis,np.eye(4)), matrix=basis.tolist())
        gm, rm = (x.d['meshes'][z['mesh']] for x,z in ((g,n),(ref,r)))
        for k in ('weights', 'extras'):
            same_json(gm.get(k, {}), rm.get(k, {}), name+'.mesh.'+k)
        same_json(n.get('weights', gm.get('weights')), r.get('weights', rm.get('weights')), name+'.weights')
        morphs.update(gm.get('extras', {}).get('targetNames', []))
        pp, qq = (primitive_payload(x,z) for x,z in ((g,i),(ref,j)))
        require(pp.keys() == qq.keys(), f'{name}: used material slots changed')
        for mat, (p, a, nv) in pp.items():
            q, b, _ = qq[mat]
            if name == MESH:
                q = dict(q, POSITION=point(basis,q['POSITION']),
                         NORMAL=q['NORMAL'] @ np.linalg.inv(linear))
                for k in q.keys() - {'POSITION','NORMAL','WEIGHTS'}:
                    if k == 'TANGENT':
                        q[k] = np.column_stack((q[k][:,:3] @ linear.T, q[k][:,3]))
                    elif k.startswith('morph/') and k.endswith(('/POSITION','/TANGENT')):
                        q[k] = q[k] @ linear.T
                    elif k.startswith('morph/') and k.endswith('/NORMAL'):
                        q[k] = q[k] @ np.linalg.inv(linear)
            same_json(textures(g, a), textures(ref, b), name+'/'+mat)
            require(p.keys() == q.keys() and all(p[k].shape == q[k].shape for k in p), f'{name}/{mat}: changed attributes')
            # The KDTree fallback needs coordinates in columns 0..2; POSITION
            # follows NORMAL lexically, so put it first for both paths.
            keys = sorted(p)
            if keys[0] != 'POSITION':
                keys.remove('POSITION'); keys.insert(0, 'POSITION')
            data = [{f'{j:03d}': d[k] for j,k in enumerate(keys)} for d in (p,q)]
            eps = np.concatenate([np.full(p[k].shape[1], GEOMETRY if k == 'POSITION' else WEIGHT) for k in keys])
            err, reordered = corner_match(*data, eps, name+'/'+mat)
            peaks['corner_attr'] = max(peaks['corner_attr'], err)
            counts.update(vertices=nv, triangles=len(p['POSITION'])//3, primitives=1, reordered=int(reordered))
    output('PASS payload', **counts, hero_joints=len(hero), rod_joints=len(rod), materials=len(g.d['materials']),
           images=len(g.images), morphs=sorted(morphs), **peaks, matrix_tol=XFORM, xyz_tol=GEOMETRY, attrib_tol=WEIGHT)
    return ids, hero, rod


class Clip:
    def __init__(self, g, a, hero, rod):
        self.g, self.name, self.tracks = g, a['name'], {}
        self.groups = {'body': [], 'rod': []}
        samplers = a['samplers']
        require(a['channels'] and {c['sampler'] for c in a['channels']} == set(range(len(samplers))),
                f'{self.name}: empty channels or unused samplers')
        for ch in a['channels']:
            i, path = (ch['target'][k] for k in ('node', 'path'))
            label = f'{self.name}/{g.name(i)}.{path}'
            require((i, path) not in self.tracks, f'{label}: duplicate channel')
            n = g.nodes[i]
            s = samplers[ch['sampler']]
            t, y = (g.data(s[k]) for k in ('input','output'))
            mode = s.get('interpolation','LINEAR')
            require(t.dtype.kind == y.dtype.kind == 'f' and t.shape[1] == 1 and t[0,0] >= 0 and
                    np.all(np.diff(t[:,0]) > 0), f'{label}: invalid exported timestamps/accessor')
            require(mode in {'LINEAR','STEP','CUBICSPLINE'}, f'{label}: unsupported interpolation {mode}')
            t = t[:,0].astype(float)
            if path == 'weights':
                m = g.d['meshes'][n['mesh']]
                default = n.get('weights', m.get('weights', [0]*len(m['primitives'][0].get('targets', []))))
                require(default and y.shape[1] == 1, f'{label}: expected named morph weights')
            else:
                require(path in {'translation','rotation','scale'} and 'matrix' not in n, f'{label}: invalid TRS channel')
                default = n.get(path, {'translation': [0,0,0], 'rotation': [0,0,0,1], 'scale': [1,1,1]}[path])
                require(y.shape[1] == len(default), f'{label}: wrong output width')
            expected = (len(t), 3 if mode == 'CUBICSPLINE' else 1, len(default))
            require(y.size == math.prod(expected), f'{label}: key/value counts differ')
            y = y.astype(float).reshape(expected)
            values = y[:, 1 if mode == 'CUBICSPLINE' else 0]
            if path == 'rotation':
                close(norm(values), 1, XFORM, f'{label}: quaternion norm')
                movement = float(np.max(1-np.abs(values @ values[0]))) > 2e-6
                offsets = np.where((values@default)[:,None] < 0, -values, values)
            else:
                movement = difference(values, values[0]) > (XFORM if path != 'weights' else .005)
                offsets = values
            tangents = mode == 'CUBICSPLINE' and difference(y[:,(0,2)], 0) > XFORM
            fixed = path == 'scale' or (path != 'weights' and (i not in hero and i not in rod or g.name(i) in {'root','grip'}))
            if fixed:
                close(offsets, default, XFORM, f'{label}: fixed channel changed')
                require(not tangents, f'{label}: fixed channel has nonzero tangents')
            elif path == 'weights':
                require(np.min(values) >= -XFORM and np.max(values) <= 1+XFORM, f'{label}: morph weights outside 0..1')
            elif movement:
                self.groups['body' if i in hero else 'rod'].append((t, i, path))
                require(mode != 'STEP', f'{label}: moving joint STEP channel')
            self.tracks[i,path] = t,y,mode
        self.duration = max(t[-1] for t, _, _ in self.tracks.values())
        require(self.duration > 0, f'{self.name}: no time span')
        for group, tracks in self.groups.items():
            require(tracks, f'{self.name}: no moving {group} channels')
            # Key reduction can trim held ends on individual channels, but each
            # moving rig must span the clip rather than one subclip being offset.
            span = min(t[0] for t,_,_ in tracks), max(t[-1] for t,_,_ in tracks)
            output(f'CLIP {self.name} {group}', moving=len(tracks), joints=len({i for _,i,_ in tracks}),
                   first=span[0], last=span[1], joint_names=sorted({g.name(i) for _,i,_ in tracks}))
            require(span[0] <= .001 and self.duration-span[1] <= .001, f'{self.name}: {group} timing does not span clip')
        self.keys = np.unique(np.concatenate([t for t,_,_ in self.tracks.values()]))
        modes = Counter(mode for _,_,mode in self.tracks.values())
        output(f'CLIP {self.name}', seconds=self.duration, channels=len(self.tracks), samplers=len(samplers),
               modes=dict(modes), unique_key_times=len(self.keys))

    def local(self, x):
        out = {}
        for (i,path), (t,y,mode) in self.tracks.items():
            if path == 'weights':
                continue
            lo = np.searchsorted(t,x,side='right')-1
            if lo < 0 or lo >= len(t)-1 or mode == 'STEP':
                value = y[max(0,lo), 1 if mode == 'CUBICSPLINE' else 0]
            else:
                dt = t[lo+1]-t[lo]
                u = (x-t[lo])/dt
                if mode == 'CUBICSPLINE':
                    _, a, at = y[lo]
                    bt, b, _ = y[lo+1]
                    value = ((2*u**3-3*u*u+1)*a + (u**3-2*u*u+u)*dt*at +
                             (-2*u**3+3*u*u)*b + (u**3-u*u)*dt*bt)
                elif path == 'rotation':
                    a,b = y[lo:lo+2,0]
                    dot = float(a@b)
                    if dot < 0:
                        b, dot = -b,-dot
                    if dot > .9995:
                        value = a*(1-u)+b*u
                    else:
                        theta = math.acos(dot)
                        value = (math.sin((1-u)*theta)*a + math.sin(u*theta)*b)/math.sin(theta)
                else:
                    value = y[lo,0]*(1-u)+y[lo+1,0]*u
            if path == 'rotation':
                require(norm(value) > 1e-6, f'{self.name}/{self.g.name(i)}: invalid interpolated quaternion at {x}')
                value = value/norm(value)
            out.setdefault(i, {})[path] = value
        return {i: trs(dict(self.g.nodes[i], **d)) for i,d in out.items()}


class Skin:
    def __init__(self, g, i):
        bind = g.bind(g.nodes[i]['skin'])
        p = list(g.primitives(i))
        self.bones = list(bind)
        self.xyz = np.concatenate([v[0] for v in p])
        offsets = np.cumsum([0]+[len(v[0]) for v in p[:-1]])
        self.triangles = np.concatenate([v[1].reshape(-1,3)+offset for v,offset in zip(p,offsets)]).astype(int)
        self.weights = np.concatenate([v[2] for v in p])
        self.local = [point(m, self.xyz) for m in bind.values()]
        self.indices = [np.flatnonzero(self.weights[:,q]) for q in range(len(bind))]

    def at(self, world):
        xyz = np.zeros_like(self.xyz, dtype=float)
        for q, i in enumerate(self.bones):
            ix = self.indices[q]
            xyz[ix] += point(world[i], self.local[q][ix])*self.weights[ix,q,None]
        return xyz


def angular_velocity(a, b, dt):
    matrices = np.swapaxes(a, -1, -2) @ b
    return np.stack([_rotvec(m) for m in matrices]) / dt


def _rotvec(m):
    q = Matrix(m.tolist()).to_quaternion()
    if q.w < 0:
        q.negate()
    return np.array(q.axis) * math.degrees(q.angle)


class PinchShell:
    """Actual exported winding knob geometry in straight, unwound socket space."""
    # Blender source bind coordinates of the authored contact vertices, converted
    # to glTF Y-up. Resolve by position AND exact expected rigid digit weight.
    PAD = {'digit1.L': (1.85,2.58159137,.17328241), 'thumb.L': (1.62,2.558,.31637308)}
    RINGS = np.array([.148,.155,.161,.169,.184,.200,.209,.213,.214])

    def __init__(self, m, rod, rc, cap):
        self.rest_crank = rc
        self.center = np.array([*cap[:2],.201])  # Source PINCH_CENTER, not the axle.
        rad = norm((rod-cap)[:,:2])
        mask = m.crank & (rad < .023) & (np.abs(rod[:,2,None]-self.RINGS).min(axis=1) < 2e-5)
        faces = m.skins[MESH].triangles
        faces = faces[mask[faces].all(axis=1)]
        # Weld only for the manifold/winding proof. BVH uses original exported
        # triangle coordinates, including material-boundary duplicate vertices.
        _, inv = np.unique(rod[faces].reshape(-1,3).round(5), axis=0, return_inverse=True)
        poly = inv.reshape(-1,3)
        directed = Counter((int(a),int(b)) for p in poly for a,b in zip(p,np.roll(p,-1)))
        require(len(poly) == 500 and all(a != b and count == directed[b,a] == 1
                for (a,b),count in directed.items()), 'exported knob shell is not the expected closed, oriented 500-triangle surface')
        active = np.unique(faces)
        self.vertices = rod[active]
        self.tree = BVHTree.FromPolygons(self.vertices.tolist(),np.searchsorted(active,faces).tolist(),all_triangles=True)
        self.bounds = bbox(self.vertices)
        self.skin = m.skins['Skin.L']
        self.digits = {}
        for name,xyz in self.PAD.items():
            weight = self.skin.weights[:,self.skin.bones.index(m.ids[name])]
            ids = np.flatnonzero(weight >= 1-WEIGHT)
            delta = norm(self.skin.xyz[ids]-xyz)
            idx = ids[delta.argmin()]
            require(delta.min() <= XFORM, f'{name} authored pad not found on weighted Skin.L')
            triangles = self.skin.triangles[(weight[self.skin.triangles] >= 1-WEIGHT).all(axis=1)]
            require(len(triangles) and idx in triangles, f'{name} pad missing from skin triangles')
            self.digits[name] = (idx,ids,triangles)
            output('PINCH marker', digit=name, vertex=idx, bind_error=delta.min(), weight=weight[idx],
                   vertices=len(ids), triangles=len(triangles))
        # Validate ray sign convention against a known interior and exterior point.
        require(self.inside(self.center) and not self.inside(self.center+[1,0,0]), 'knob shell interior test failed')
        output('PINCH shell', triangles=len(faces), exported_vertices=len(active), welded_vertices=len(set(inv)),
               center=self.center.tolist())

    def inside(self, xyz):
        if np.any(xyz <= self.bounds[0]) or np.any(xyz >= self.bounds[1]):
            return False
        # Cast through the actual watertight mesh (not a proxy radius). Offset
        # each hit to avoid counting the same triangle multiple times.
        q = Vector(xyz)
        direction = Vector((.78437,.43761,.43927)).normalized()
        count = 0
        for _ in range(20):
            co,_,_,_ = self.tree.ray_cast(q,direction)
            if co is None:
                return bool(count % 2)
            count += 1
            q = co + 1e-6*direction
        raise ValueError('could not classify point in exported knob shell')

    def markers(self, xyz_s, crank):
        to_rest = self.rest_crank @ np.linalg.inv(crank)
        knob = (np.linalg.inv(to_rest) @ np.r_[self.center,1])[:,:3]
        pads = np.stack([xyz_s[:,idx] for idx,_,_ in self.digits.values()],axis=1)
        pad_shadow = pads.mean(axis=1)
        def follow(signal):
            residue = (signal-signal.mean(axis=0))-(knob-knob.mean(axis=0))
            return float(np.sqrt(np.mean(norm(residue)**2)))
        return to_rest,pads,follow(pad_shadow),[follow(pads[:,i]) for i in range(pads.shape[1])]

    def check(self, xyz, time, inv_s, crank, gate):
        xyz_s = (xyz @ inv_s[:,:3,:3].transpose(0,2,1)) + inv_s[:,None,:3,3]
        to_rest,_,rms,per_digit = self.markers(xyz_s,crank)
        rest = xyz_s @ to_rest[:,:3,:3].transpose(0,2,1) + to_rest[:,None,:3,3]
        p = np.stack([rest[:,idx] for idx,_,_ in self.digits.values()],axis=1)
        v = (p-self.center)[:,:,:2]
        sides = angle(v[:,0],v[:,1])
        output('PINCH follow', midpoint_rms=rms, index_rms=per_digit[0], thumb_rms=per_digit[1],
               radial_side_deg_min=sides.min(), radial_side_deg_max=sides.max(),
               non_opposed_samples=int((sides < 90).sum()), worst_side_time=time[sides.argmin()],
               required_opposition_deg=90)
        gate(rms <= TOL['hand_circle_rms'], 'exposed index/thumb pad midpoint does not track knob orbit')
        gate(sides.min() >= 90, 'index/thumb pads do not stay on opposed sides of knob')
        for name,(idx,ids,tri) in self.digits.items():
            d = np.array([self.tree.find_nearest(Vector(z))[3] for z in rest[:,idx]])
            center_err = norm(rest[:,idx]-self.center)
            gaps, depths, overlap = [], [], []
            for frame in rest:
                verts = frame[ids]
                hits = [self.tree.find_nearest(Vector(x))[3] for x in verts]
                inside = [self.inside(x) for x in verts]
                depths.append(max((dist for dist,yes in zip(hits,inside) if yes),default=0.))
                digit = BVHTree.FromPolygons(verts.tolist(),np.searchsorted(ids,tri).tolist(),all_triangles=True)
                overlap.append(len(digit.overlap(self.tree)))
                gaps.append(min(min(hits),min(digit.find_nearest(Vector(x))[3] for x in self.vertices)))
            gaps,depths,overlap = map(np.asarray,(gaps,depths,overlap))
            output('PINCH contact', digit=name, samples=len(time), exact_pad_to_shell_max=d.max(),
                   over_shell_tol=int((d>TOL['contact']).sum()), worst_pad_time=time[d.argmax()],
                   pad_to_center_max=center_err.max(), surface_gap_upper_bound_max=gaps.max(),
                   inside_vertex_depth_max=depths.max(), worst_depth_time=time[depths.argmax()],
                   mesh_intersection_samples=int((overlap>0).sum()))
            gate(d.max() <= TOL['contact'] and center_err.max() <= TOL['contact_center'], f'{name} authored pad leaves knob shell')
            gate(depths.max() <= TOL['knob_penetration'], f'{name} penetrates knob beyond tolerance')
        # Negative control: freeze the SAME exported pad geometry in socket
        # space at the initial grasp while leaving actual crank turning intact.
        frozen = np.broadcast_to(xyz_s[[0]],xyz_s.shape)
        nc,_,fail_rms,_ = self.markers(frozen,crank)
        nc_d = [max(self.tree.find_nearest(Vector(z))[3] for z in
                    (nc @ np.r_[frozen[0,idx],1])[:,:3]) for idx,_,_ in self.digits.values()]
        output('PINCH negative control (hands frozen in socket)', midpoint_rms=fail_rms,
               index_max_shell_gap=nc_d[0], thumb_max_shell_gap=nc_d[1],
               expected_rejection=fail_rms > TOL['hand_circle_rms'] and min(nc_d) > TOL['contact'])
        require(fail_rms > TOL['hand_circle_rms'] and min(nc_d) > TOL['contact'], 'frozen-digit negative control did not reject contact and follow')


class Motion:
    def __init__(self, g, ref, ids, hero, rod):
        self.g, self.ids, self.hero, self.rod = g, ids, hero, rod
        self.skins = {n: Skin(g, ids[n]) for n in (MESH,'Boot.L','Boot.R','Glove.L','Glove.R','Skin.L')}
        self.sx, self.rh, self.lh, self.cr = (ids[n] for n in (SOCKET,'hand.R','hand.L','crank'))
        rs, rh = (ref.n(n) for n in (SOCKET,'hand.R'))
        self.hold = np.linalg.inv(ref.world[rh]) @ ref.world[rs]
        self.rod_rest = {i: ref.locals[ref.n(g.name(i))] for i in rod}
        self.default_rod = g.positions(ids[MESH], list(g.primitives(ids[MESH])),
                                       g.worlds(self.rod_rest))
        reference_rod = point(np.linalg.inv(g.world[self.sx]), self.default_rod)
        weights = self.skins[MESH].weights
        cols = {g.name(j): q for q,j in enumerate(self.skins[MESH].bones)}
        self.crank = weights[:,cols['crank']] > WEIGHT
        self.cork = (reference_rod[:,1] >= -.135) & (reference_rod[:,1] <= .105) & (weights[:,cols['grip']] > .9998)
        self.tip = (reference_rod[:,1] >= reference_rod[:,1].max()-.12) & (weights[:,cols['flex.4']] > .5)
        require(self.crank.any() and self.cork.any() and self.tip.any(), 'rod marker masks empty')
        # Actual knob cap and grip rings: Tideglass source puts these along the
        # GLB socket +Z axle. Recover center from exported crank-weighted geometry.
        cap = self.crank & (reference_rod[:,2] > reference_rod[self.crank,2].max()-.0005)
        require(cap.sum() >= 4, f'knob cap does not resolve to a ring: {cap.sum()} vertices')
        cap_center = bbox(reference_rod[cap]).mean(axis=0)
        close(cap_center, [.236,.221,.214], GEOMETRY, 'Tideglass knob cap geometry')
        knob_center = cap_center - [0,0,.017]
        rc = np.linalg.inv(g.world[self.sx]) @ g.worlds(self.rod_rest)[self.cr]
        self.knob = point(np.linalg.inv(rc), knob_center)
        self.knob_line = point(np.linalg.inv(rc), [cap_center-[0,0,.057], cap_center])
        self.pinch = PinchShell(self, reference_rod, rc, cap_center)
        self.radius = norm(knob_center[:2]-rc[:2,3])
        self.tip_rest = reference_rod[self.tip].mean(axis=0)
        self.boots = {n: Skin(ref, ref.n(n)).at(ref.world) for n in ('Boot.L','Boot.R')}
        # Use the candidate's vertex order for dynamic drift, and the accepted
        # fixture for the floor/bounds so a statically displaced foot cannot pass.
        self.floor = {n: v[:,1].min() for n,v in self.boots.items()}
        self.stance = {n: bbox(v) for n,v in self.boots.items()}
        output('MARKERS', crank_vertices=self.crank.sum(), cap_vertices=cap.sum(), cork_vertices=self.cork.sum(),
               tip_vertices=self.tip.sum(), knob_cap=cap_center.tolist(), orbit_radius=self.radius,
               reference_floor=self.floor, rod_socket_bbox=bbox(reference_rod).tolist())

    def run(self, clip, errors):
        def gate(yes, label):
            if not yes:
                msg = f'{clip.name}: {label}'
                errors.append(msg)
                output('FAIL '+msg)
        g = self.g
        duration = clip.duration
        t = np.unique(np.r_[np.linspace(0,duration,math.ceil(duration*HZ)+1), clip.keys,
                            (clip.keys[:-1]+clip.keys[1:])/2])
        locals_ = [clip.local(x) for x in t]
        worlds = [g.worlds(m) for m in locals_]
        W = np.asarray([[w[i] for i in range(len(g.nodes))] for w in worlds])
        socket, right, left, crank = (W[:,j] for j in (self.sx,self.rh,self.lh,self.cr))
        inv_s = np.linalg.inv(socket)
        held = np.linalg.inv(right) @ socket
        attach = difference(held, self.hold)
        attach_scale = difference(np.swapaxes(socket[:,:3,:3],1,2) @ socket[:,:3,:3], np.eye(3))
        gate(max(attach,attach_scale) <= XFORM, 'right-hand socket moved relative to approved grip or scaled')
        hand_travel = norm(right[:,:3,3]-right[0,:3,3]).max()
        glove = np.stack([self.skins['Glove.R'].at(w) for w in worlds])
        cork_gap = norm(glove-socket[:,None,:3,3]).min(axis=1).max()
        gate(cork_gap <= .15, 'right glove no longer reaches cork origin (nearest vertex > .15)')
        output(f'MOTION {clip.name}', samples=len(t), max_step_s=np.diff(t).max(),
               attach_matrix_max=attach, socket_orthogonal_max=attach_scale, attachment_tol=XFORM,
               right_hand_travel=hand_travel, right_glove_to_cork_origin_max=cork_gap)
        for n in ('Boot.L','Boot.R'):
            b = np.stack([self.skins[n].at(w) for w in worlds])
            drift = norm((b-b[0])[:,:,[0,2]]).max()
            sole = np.abs(b[:,:,1].min(axis=1)-self.floor[n]).max()
            bounds = np.stack([b.min(axis=1), b.max(axis=1)],axis=1)
            stance = np.abs(bounds[:,:,[0,2]]-self.stance[n][:,[0,2]]).max()
            output(f'BOOTS {clip.name} {n}', vertices=b.shape[1], drift_xz=drift, floor_y_error=sole, bounds_xz_error=stance)
            gate(drift <= TOL['boot_xz'] and sole <= TOL['sole_y'] and stance <= TOL['boot_xz'], f'{n} did not stay planted')
        rod_v = np.stack([self.skins[MESH].at(w) for w in worlds])
        def socket_space(xyz):
            return (xyz-socket[:,None,:3,3]) @ socket[:,:3,:3]
        rod_s = socket_space(rod_v)
        tip = rod_s[:, self.tip].mean(axis=1)
        deviation = tip-self.tip_rest
        bend = norm(deviation)
        rigid_tip = np.stack([point(m,self.tip_rest) for m in socket])
        axes = socket[:,:3,1]
        flex = {g.name(j): matrix_angle(m[:3,:3], np.stack([x.get(j,g.locals[j])[:3,:3] for x in locals_]))
                for j,m in self.rod_rest.items() if g.name(j).startswith('flex.')}
        peak_flex = {k: round(float(v.max()),6) for k,v in flex.items()}
        # Compare accumulated bend along the chain at the same instant, using
        # accepted straight joint axes in socket space. This rejects a stiff rod
        # doing its entire 'bend' from one lead joint or counter-rotating kinks.
        rest_w = g.worlds(self.rod_rest)
        inv_rest = np.linalg.inv(rest_w[self.sx])
        k_bend = int(np.argmax(bend))
        chain = [self.ids[f'flex.{i}'] for i in range(1,5)]
        cumulative = np.array([angle((inv_rest @ rest_w[j])[:3,1], (inv_s[k_bend] @ W[k_bend,j])[:3,1]) for j in chain])
        peak_bend = float(bend.max())
        gate(peak_bend >= TOL['bend'] or clip.name == 'Reel', 'rod tip never bends sufficiently')
        if clip.name != 'Reel':
            gate(min(peak_flex.values()) >= TOL['flex_deg'] and hand_travel >= TOL['hand_travel'],
                 'one or more flex bones or the casting hand are held')
            gate(cumulative[-1]-cumulative[0] >= TOL['flex_deg'] and np.diff(cumulative).min() >= -TOL['flex_deg'],
                 'tip bend does not build progressively along the rod')
        # Counterfactual: freeze only the crank to its approved rotation, retaining
        # all actual body and flex samples. This tests weighted isolation in motion.
        no_crank = [g.worlds(m | {self.cr: self.rod_rest[self.cr]}) for m in locals_]
        rod_fixed = np.stack([self.skins[MESH].at(w) for w in no_crank])
        winding_delta = norm(rod_v-rod_fixed)
        crank_moved, other = winding_delta[:,self.crank].max(), winding_delta[:,~self.crank].max()
        cork_still = norm(rod_s[:,self.cork]-rod_s[[0]][:,self.cork]).max()
        output(f'ROD {clip.name}', peak_tip_bend=peak_bend, peak_bend_time=t[k_bend], flex_peak_degrees=peak_flex, accumulated_at_peak_deg=np.round(cumulative,6).tolist(),
               crank_moved=crank_moved, crank_spill=other, cork_socket_drift=cork_still)
        gate(max(other,cork_still) <= TOL['still'], 'crank has non-crank spill or cork drifts in socket')
        if clip.name in {'Cast','Pull'}:
            gate(crank_moved <= TOL['still'], 'crank turns during a non-reeling action')
        if clip.name == 'Cast':
            pre = int(np.argmin(rigid_tip[:,2]))  # Blender -Y / GLB +Z is forward.
            post = pre+int(np.argmax(rigid_tip[pre:,2]))
            forward = rigid_tip[post,2]-rigid_tip[pre,2]
            swing = float(angle(axes[pre],axes[post]))
            load = rigid_tip[0,2]-rigid_tip[pre,2]
            # Rebound is a sign reversal of socket-local tip deflection, not just
            # a moving grip or a monotonic decay toward a straight rod.
            pre_release = (t <= t[post])
            k = int(np.argmax(np.where(pre_release,bend,-1)))
            signed = deviation @ (deviation[k]/max(bend[k],1e-8))
            rebound = -float(signed[k:].min())
            kr = k+int(np.argmin(signed[k:]))
            # Measure the stroke timing on its own regular grid rather than on
            # near-duplicate exported/analysis timestamps.
            speed_t = np.linspace(t[pre],t[post],101)
            speed = np.diff(np.interp(speed_t,t,rigid_tip[:,2]))/max(speed_t[1]-speed_t[0],1e-8)
            output('CAST', load_backward=load, forward_sweep=forward, swing_deg=swing, load_time=t[pre],
                   forward_peak_time=t[post], peak_forward_speed=speed.max(),
                   pre_release_bend=bend[k], rebound=rebound, rebound_time=t[kr], settle_bend=bend[-1])
            gate(0 < pre < post < len(t)-1 and load >= .10 and forward >= TOL['cast_forward'] and swing >= TOL['cast_swing_deg'],
                 'missing ordered load and forward casting sweep')
            gate(bend[k] >= TOL['bend'] and rebound >= TOL['cast_rebound'] and k < kr < len(t)-1 and bend[-1] <= max(.065,bend[0]+.015),
                 'missing post-load tip reversal and settling')
            signature = axes[post]
        elif clip.name == 'Pull':
            k = int(np.argmax(rigid_tip[:,1]))
            lift = rigid_tip[k,1]-max(rigid_tip[0,1],rigid_tip[-1,1])
            loaded = (bend >= TOL['pull_sustain']) & (rigid_tip[:,1] >= rigid_tip[0,1]+.12)
            run, best = 0., 0.
            for hit, dt in zip(loaded[:-1] & loaded[1:],np.diff(t)):
                run = run+dt if hit else 0.
                best = max(run,best)
            output('PULL', high_time=t[k], lift=lift, bend_at_lift=bend[k], sustained_loaded_seconds=best,
                   sustained_loaded_fraction=best/duration, settle_bend=bend[-1])
            gate(0 < k < len(t)-1 and lift >= TOL['pull_lift'] and bend[k] >= TOL['pull_sustain'] and best >= .15*duration,
                 'missing lift, sustained flex under load, or lowering')
            gate(bend[-1] <= max(.065,bend[0]+.015), 'rod remains loaded after Pull recovery')
            signature = axes[k]
        else:
            self.reel(clip,t,crank,inv_s,worlds,crank_moved,gate)
            signature = None
        return {'right': right[[0,-1],:3,3], 'axis': axes[[0,-1]], 'signature': signature}

    def reel(self,clip,t,crank,inv_s,worlds,crank_moved,gate):
        # Check actual axle motion relative to grip (not character/world frame).
        rel = inv_s @ crank
        knob = (crank[:,:3,:3] @ self.knob) + crank[:,:3,3]
        knob_s = (rel[:,:3,:3] @ self.knob) + rel[:,:3,3]
        pivot = rel[:,:3,3]
        radial = knob_s-pivot
        phase = np.unwrap(np.arctan2(radial[:,1],radial[:,0]))
        degrees = np.degrees(phase-phase[0])
        turn = abs(degrees[-1]); travel = np.abs(np.diff(degrees)).sum()
        axis_tilt = float(angle(rel[:,:3,1], np.array([0,0,1])).max())
        axis_drift = norm(pivot-pivot[0]).max()
        gloves = np.stack([self.skins['Glove.L'].at(w) for w in worlds])
        p0,p1 = (crank[:,:3,:3] @ self.knob_line.T + crank[:,:3,3,None]).transpose(2,0,1)
        axis = p1-p0
        d = gloves-p0[:,None,:]
        param = np.clip(np.sum(d*axis[:,None,:],axis=2)/np.sum(axis**2,axis=1)[:,None],0,1)
        to_axis = norm(d-param[:,:,None]*axis[:,None,:]).min(axis=1)
        center_gap = norm(gloves-knob[:,None,:]).min(axis=1)
        output('REEL winding', revolution_deg=turn, total_travel_deg=travel, axis_tilt_deg=axis_tilt,
               axle_drift=axis_drift, orbit_radius_min=norm(radial[:,:2]).min(), orbit_radius_max=norm(radial[:,:2]).max())
        output('REEL fingerless glove diagnostic (not a gate)', glove_to_knob_axis_p95=np.quantile(to_axis,.95),
               glove_to_knob_axis_max=to_axis.max(), glove_to_knob_center_max=center_gap.max(),
               worst_time=t[to_axis.argmax()])
        gate(abs(turn-360) <= TOL['winding_deg'] and abs(travel-360) <= 2*TOL['winding_deg'] and crank_moved >= .12,
             'crank does not make one full, substantially monotonic revolution')
        gate(axis_tilt <= TOL['crank_axis_deg'] and axis_drift <= TOL['still'], 'crank wobbles or axle slides')
        skin = np.stack([self.skins['Skin.L'].at(w) for w in worlds])
        self.pinch.check(skin, t, inv_s, rel, gate)
        # One-sided finite differences very close to seam, not the irregular
        # union sampling grid, and check every skeleton joint plus socket.
        dt = min(1/(HZ*2), clip.duration/100)
        ids = list(self.hero)+list(self.rod)+[self.sx]
        times = (0,dt,clip.duration-dt,clip.duration)
        m = np.array([[w[j] for j in ids] for w in (self.g.worlds(clip.local(x)) for x in times)])
        xyz, rot = m[:,:,:3,3], m[:,:,:3,:3]
        pe = norm(xyz[-1]-xyz[0]); re = matrix_angle(rot[0],rot[-1])
        ve = norm((xyz[1]-xyz[0]-(xyz[-1]-xyz[-2]))/dt)
        ae = norm(angular_velocity(rot[0],rot[1],dt)-angular_velocity(rot[-2],rot[-1],dt))
        def worst(v):
            return f'{v.max():.7g}@{self.g.name(ids[v.argmax()])}'
        output('REEL seam', delta_t_s=dt, pose_position=worst(pe), pose_deg=worst(re),
               speed_units_per_s=worst(ve), angular_deg_per_s=worst(ae))
        gate(pe.max() <= TOL['seam_pos'] and re.max() <= TOL['seam_deg'] and ve.max() <= TOL['seam_speed'] and
             ae.max() <= TOL['seam_angular_deg_s'], 'loop seam fails joint pose or velocity continuity')


def blender_play(g, motion, clips):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    require('FINISHED' in bpy.ops.import_scene.gltf(filepath=str(g.path)), 'Blender GLB import failed')
    scene = bpy.context.scene
    objects = scene.objects
    arms = [objects[n] for n in (HERO,RIG)]
    for ob, joints in zip(arms,(motion.hero,motion.rod)):
        require(ob.type == 'ARMATURE' and set(ob.data.bones.keys()) == {g.name(i) for i in joints},
                f'Blender import: missing armature or changed joints for {ob.name}')
    ob = objects[SOCKET]
    require(ob.parent == arms[0] and ob.parent_type == 'BONE' and ob.parent_bone == 'hand.R',
            'Blender import: lost hand.R bone parenting')
    images = [(im.name,tuple(im.size),bool(im.packed_file)) for im in bpy.data.images if im.source not in {'GENERATED','VIEWER'}]
    require(len(images) == len(g.images) and all(w > 0 and h > 0 and packed for _,(w,h),packed in images),
            f'Blender data: unexpected images {images}')
    morph = objects['Expression • relaxed smile'].data.shape_keys
    require(morph and set(morph.key_blocks.keys()) >= {'Reel effort','Victory grin'}, 'Blender import: lost expression shapes')
    output('BLENDER import', objects=len(objects), packed_images=images, morph_keys=list(morph.key_blocks.keys()),
           playback_fps=scene.render.fps/scene.render.fps_base)
    animated_ids = [x for x in objects if x.animation_data] + [x for x in bpy.data.shape_keys if x.animation_data]
    for arm in arms:
        tracks = set(t.name for t in arm.animation_data.nla_tracks) if arm.animation_data else set()
        require(tracks == {c.name for c in clips}, f'Blender {arm.name}: independently playable takes {sorted(tracks)} != {[c.name for c in clips]}')
    playback_tests = [(None,0.)] if not clips else [(c,u*c.duration) for c in clips for u in (0,.203,.481,.773,1)]
    tested = Counter()
    worst = {}
    sample_errors = []
    for clip, secs in playback_tests:
        name = clip.name if clip else 'static'
        for x in animated_ids:
            ad = x.animation_data
            ad.use_nla = False
            tracks = [t for t in ad.nla_tracks if t.name == name]
            require(len(tracks) <= 1 and all(len(t.strips) == 1 for t in tracks), f'Blender {x.name}/{name}: ambiguous take')
            strip = tracks[0].strips[0] if tracks else None
            ad.action = strip.action if strip else None
            if strip:
                ad.action_slot = strip.action_slot
        f = secs*scene.render.fps/scene.render.fps_base
        scene.frame_set(math.floor(f), subframe=f%1)
        w = g.worlds(clip.local(secs)) if clip else g.world
        err = difference(np.asarray(ob.matrix_world), C @ w[motion.sx] @ C.T)
        box_err = max(difference(bbox(evaluated(objects[n])), bbox(point(C,s.at(w)))) for n,s in motion.skins.items())
        tested[name] += 1
        old = worst.get(name,(0.,0.))
        worst[name] = max(old[0],err),max(old[1],box_err)
        if max(err,box_err) > .010:
            sample_errors.append((name,secs,err,box_err))
    for n,(sock,box) in worst.items():
        output('BLENDER playback', take=n, samples=tested[n], socket_matrix_error=sock, skinned_bounds_error=box, tolerance=.010)
    require(not sample_errors, f'Blender re-import playback disagrees with runtime GLB: {sample_errors}')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('candidate', type=Path)
    ap.add_argument('--static-fixture', action='store_true')
    ap.add_argument('--seconds', type=float, nargs=3, metavar=('CAST','REEL','PULL'))
    args = ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    output('THRESHOLDS', **TOL)
    output('AUX LIMITS', duration_s=.001, moving_group_span_s=.001, right_glove_origin=.15,
           cast_backload=.10, settled_bend_floor=.065, settled_bend_above_start=.015,
           pull_min_raised_tip=.12, pull_min_loaded_fraction=.15,
           winding_path_deg=2*TOL['winding_deg'], min_crank_motion=.12,
           runtime_grid_hz=HZ, blender_playback_tol=.010)
    g, ref = GLB(args.candidate.resolve()), GLB(REF)
    ids, hero, rod = contract(g,ref)
    motion = Motion(g,ref,ids,hero,rod)
    a = g.d.get('animations',[])
    names = [c.get('name') for c in a]
    errors, clips, poses = [], [], {}
    output('TAKES', count=len(names), names=names)
    if args.static_fixture:
        require(not names, f'static-fixture mode requires zero clips, found {names}')
        output('SKIP animation: fixture mode')
    else:
        require(Counter(names) == Counter(NAMES), f'expected exactly {NAMES}, found {names}')
        for name in NAMES:
            try:
                clip = Clip(g, a[names.index(name)], hero,rod)
                clips.append(clip)
                if args.seconds:
                    close(clip.duration,args.seconds[NAMES.index(name)],.001,f'{name} duration seconds')
                poses[name] = motion.run(clip,errors)
            except (ValueError,KeyError,IndexError,TypeError,RuntimeError) as exc:
                errors.append(f'{name}: {exc}')
                output(f'FAIL {name}: {exc}')
        if len(poses) == 3:
            points = np.concatenate([poses[n]['right'] for n in NAMES])
            vectors = np.concatenate([poses[n]['axis'] for n in NAMES])
            ready_dr = norm(points[:,None]-points[None,:]).max()
            ready_da = angle(vectors[:,None],vectors[None,:]).max()
            distinction = float(angle(poses['Cast']['signature'],poses['Pull']['signature']))
            output('TRANSITIONS', ready_pairwise_right_hand_max=ready_dr, ready_pairwise_rod_axis_deg_max=ready_da,
                   cast_forward_vs_pull_high_rod_axis_deg=distinction)
            if ready_dr > TOL['ready_hand'] or ready_da > TOL['ready_deg']:
                errors.append('hand / rod start and end poses are not compatible')
            if distinction < TOL['pull_distinct_deg']:
                errors.append('Pull lift is not sufficiently different from Cast release')
    if len(clips) == len(names):
        try:
            blender_play(g,motion,clips)
        except (ValueError,KeyError,IndexError,TypeError,RuntimeError) as exc:
            errors.append(str(exc))
    else:
        output('SKIP cross-runtime playback: malformed clip channels')
    output('MANUAL: timing/readability, full-body transitions, actual glove grasp/penetration, animation silhouette and materials in intended preview. Scene authorability not tested by this GLB checker.')
    require(not errors, f'{len(errors)} acceptance failure(s): ' + '; '.join(errors))
    output('PASS static fixture' if args.static_fixture else 'PASS fishing GLB numerical checks')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        output(f'FAIL {exc}')
        raise
