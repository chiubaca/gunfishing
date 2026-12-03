"""Posterior support arc on the exact triangulated Trial B bind surface."""
import numpy as np


def layout(faces):
    # Two cross-counter spans straddling section 11 (the failed edge).
    # Include the original diagonals in each cut: nothing moves off the old
    # triangulated surface, even where an old quad isn't planar.
    cut = set()
    for a, b, c in faces:
        for u, v in ((a, b), (b, c), (c, a)):
            x, y = sorted((u, v))
            i, j = divmod(x, 19)
            k, l = divmod(y, 19)
            if i in (10, 11) and k == i+1 and 2 <= j <= 16 and 2 <= l <= 16:
                cut.add((x, y))
    parents = np.array(sorted(cut))
    midpoint = {tuple(pair): 285+i for i, pair in enumerate(parents)}
    children = {}
    for i, tri in enumerate(faces):
        a, b, c = map(int, tri)
        for _ in range(3):
            ab = midpoint.get(tuple(sorted((a, b))))
            ac = midpoint.get(tuple(sorted((a, c))))
            bc = midpoint.get(tuple(sorted((b, c))))
            if ab is not None and bc is not None and ac is None:
                children[i] = [(b, bc, ab), (a, ab, bc), (a, bc, c)]
                break
            if ab is not None and bc is None and ac is None:
                children[i] = [(a, ab, c), (ab, b, c)]
                break
            a, b, c = b, c, a
        else:
            assert not any(x is not None for x in (ab, ac, bc))
    return parents, children


def support(faces):
    parents, changed = layout(faces)
    # This includes unchanged triangles; their original index is recorded for
    # intersection classification and neutral barycentric comparisons.
    out, owner = [], []
    for i, old in enumerate(faces):
        for tri in changed.get(i, [old]):
            out.append(tri)
            owner.append(i)
    return parents, np.array(out), np.array(owner)


def field_ids(parents):
    # Foot-led bottom, row 9 and row 13 are fixed. Keep the cuffward crown
    # of row 10 in B's field to support the existing boot opening.
    old = [i*19+j for i in (10, 11, 12) for j in range(2, 17)
           if not (i == 10 and 8 <= j <= 10)]
    new = [285+i for i, (a, b) in enumerate(parents)
           if not (a%19 == b%19 and a%19 in (2, 16))]
    return np.array(old+new)
