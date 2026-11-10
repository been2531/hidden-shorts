"""Shared beat-staging helpers for assembly factories (per-caption cameras + isolate)."""


def exploded_pos(pos, explode, max_len=4.0):
    pos = list(pos or [0, 0, 0])
    ex = list(explode or [0, 0, 0])[:3]
    while len(ex) < 3:
        ex.append(0.0)
    L = (ex[0] ** 2 + ex[1] ** 2 + ex[2] ** 2) ** 0.5
    if L > max_len and L > 0:
        s = max_len / L
        ex = [v * s for v in ex]
    return [pos[i] + ex[i] for i in range(3)]


def cam_toward(look, offset):
    return [look[i] + offset[i] for i in range(3)], list(look)


def hold_keys(beats, step=0.028):
    """Repeat each beat's camera often enough that house-look callouts cannot insert.

    beats: iterable of (u0, u1, pos, look)
    """
    beats = list(beats)
    keys = []
    n = len(beats)
    for i, (u0, u1, pos, look) in enumerate(beats):
        u0, u1 = float(u0), float(u1)
        if u1 <= u0:
            continue
        last = 1.0 if (i == n - 1 and u1 >= 1 - 1e-6) else round(u1 - 0.0005, 4)
        samples = [u0]
        u = u0 + step
        while u < last - 1e-4:
            samples.append(u)
            u += step
        if last > samples[-1] + 1e-5:
            samples.append(last)
        for s in samples:
            s = round(s, 4)
            if keys and s <= keys[-1][0] + 1e-5:
                continue
            keys.append([s, list(pos), list(look)])
    if not keys:
        return keys
    if keys[0][0] > 0:
        keys.insert(0, [0.0, list(keys[0][1]), list(keys[0][2])])
    if keys[-1][0] < 1:
        keys.append([1.0, list(keys[0][1]), list(keys[0][2])])
    else:
        keys[-1] = [1.0, list(keys[0][1]), list(keys[0][2])]
    return keys


def isolate_actions(part_names, beats, ghost=0.20, fade=0.014, ghost_for=None):
    """One alpha action per part. beats: (u0, u1, featured_set|None).

    featured_set is None -> everyone fully visible (assembled / overview).
    Otherwise featured parts stay at 1.0 and the rest fade to `ghost`.
    ghost_for(name, feat, u0, u1), if set, overrides the off-target alpha
    so a close-up can hide the shell while leaving sibling parts faintly visible.
    """
    names = list(part_names)
    actions = []
    for name in names:
        ks = []
        for item in beats:
            u0, u1, feat = item[0], item[1], item[2]
            on = feat is None or name in feat
            if on:
                target = 1.0
            elif ghost_for is not None:
                target = ghost_for(name, feat, u0, u1)
            else:
                target = ghost
            a = round(float(u0) + fade, 4)
            b = round(max(a + 0.004, float(u1) - fade * 0.5), 4)
            ks.append([a, target])
            ks.append([b, target])
        if not ks:
            continue
        if ks[0][0] > 0:
            ks.insert(0, [0.0, ks[0][1]])
        if ks[-1][0] < 1:
            ks.append([1.0, 1.0])
        actions.append({"parts": [name], "alpha": ks, "ease": "sine"})
    return actions


def focus_part_keys(beats):
    """Time-keyed focus_parts list for assembly.js applyAutoFrame.

    beats: iterable of (u0, u1, names|None) or (u0, names|None).
    None = default framing (opaque parts). Consecutive identical targets
    are coalesced. One key is emitted at each change, starting at u=0.
    """
    keys = []
    for item in beats:
        item = tuple(item)
        if len(item) >= 3:
            u0, _u1, feat = item[0], item[1], item[2]
        else:
            u0, feat = item[0], item[-1]
        names = None if feat is None else sorted(feat)
        if keys and keys[-1][1] == names:
            continue
        keys.append([round(float(u0), 5), names])
    if keys and keys[0][0] > 0:
        keys.insert(0, [0.0, keys[0][1]])
    return keys

