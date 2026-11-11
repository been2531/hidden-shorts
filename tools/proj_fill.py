"""Projected-fill math for the same GLB in Three.js and Blender.

Three.js exports the Z-up assembly as-is. Blender's glTF importer then
maps (x, y, z) -> (x, -z, y). Undoing that rotation makes the projected
AABB fill match Three.js on the same camera (vertical FOV, 9:16).
"""
from __future__ import annotations

import math


SAFE_X0, SAFE_X1 = 0.08, 0.92
CAPTION_TOP = 1282 / 1920
CAPTION_MARGIN = 24 / 1920
CAPTION_FIT = CAPTION_TOP - CAPTION_MARGIN
SAFE_Y0 = 0.08
SAFE_Y1 = CAPTION_FIT


def yup_from_zup(p):
    """Blender glTF import: (x, y, z)_three -> (x, -z, y)_blender."""
    x, y, z = p
    return (x, -z, y)


def zup_from_yup(p):
    """Undo Blender glTF import: (x, y, z)_blender -> (x, z, -y)_three."""
    x, y, z = p
    return (x, z, -y)


def aabb_corners(bmin, bmax):
    xs = (bmin[0], bmax[0])
    ys = (bmin[1], bmax[1])
    zs = (bmin[2], bmax[2])
    return [(x, y, z) for x in xs for y in ys for z in zs]


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _norm(v):
    n = math.sqrt(_dot(v, v)) or 1.0
    return (v[0] / n, v[1] / n, v[2] / n)


def quat_xyzw_from_look(pos, target, up=(0.0, 0.0, 1.0)):
    """Three.js camera lookAt: local -Z points at target. Returns (x, y, z, w)."""
    z_axis = _norm(_sub(pos, target))  # camera +Z (back)
    x_axis = _cross(up, z_axis)
    if math.sqrt(_dot(x_axis, x_axis)) < 1e-8:
        x_axis = _cross((0.0, 1.0, 0.0), z_axis)
    x_axis = _norm(x_axis)
    y_axis = _cross(z_axis, x_axis)
    # rotation matrix columns = camera axes
    m00, m01, m02 = x_axis[0], y_axis[0], z_axis[0]
    m10, m11, m12 = x_axis[1], y_axis[1], z_axis[1]
    m20, m21, m22 = x_axis[2], y_axis[2], z_axis[2]
    trace = m00 + m11 + m22
    if trace > 0:
        s = math.sqrt(trace + 1.0) * 2.0
        w = 0.25 * s
        x = (m21 - m12) / s
        y = (m02 - m20) / s
        z = (m10 - m01) / s
    elif m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2.0
        w = (m21 - m12) / s
        x = 0.25 * s
        y = (m01 + m10) / s
        z = (m02 + m20) / s
    elif m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2.0
        w = (m02 - m20) / s
        x = (m01 + m10) / s
        y = 0.25 * s
        z = (m12 + m21) / s
    else:
        s = math.sqrt(1.0 + m22 - m00 - m11) * 2.0
        w = (m10 - m01) / s
        x = (m02 + m20) / s
        y = (m12 + m21) / s
        z = 0.25 * s
    return (x, y, z, w)


def _quat_to_matrix(q):
    x, y, z, w = q
    return (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    )


def project_points_fill(points, cam_pos, quat_xyzw, fov_v_deg, width=1080, height=1920):
    """Fill = max(bw/safeW, bh/safeH), matching assembly.js measurePointsInFrame."""
    rot = _quat_to_matrix(quat_xyzw)
    # view = R^T * (p - pos); Three.js camera looks down local -Z
    def view_of(p):
        d = _sub(p, cam_pos)
        return (
            rot[0][0] * d[0] + rot[1][0] * d[1] + rot[2][0] * d[2],
            rot[0][1] * d[0] + rot[1][1] * d[1] + rot[2][1] * d[2],
            rot[0][2] * d[0] + rot[1][2] * d[1] + rot[2][2] * d[2],
        )

    fov = math.radians(fov_v_deg)
    fy = 1.0 / math.tan(fov / 2.0)
    aspect = width / float(height)
    fx = fy / aspect
    xs, ys = [], []
    for p in points:
        vx, vy, vz = view_of(p)
        if not (-vz > 1e-4):
            continue
        ndc_x = (vx * fx) / (-vz)
        ndc_y = (vy * fy) / (-vz)
        xs.append((ndc_x * 0.5 + 0.5) * width)
        ys.append((-ndc_y * 0.5 + 0.5) * height)
    if not xs:
        return 0.0
    x0, x1 = min(xs), max(xs)
    y0, y1 = min(ys), max(ys)
    safe_w = (SAFE_X1 - SAFE_X0) * width
    safe_h = (SAFE_Y1 - SAFE_Y0) * height
    return max((x1 - x0) / max(safe_w, 1e-6), (y1 - y0) / max(safe_h, 1e-6))


def projected_aabb_fill(bmin, bmax, cam_pos, quat_xyzw, fov_v_deg, width=1080, height=1920):
    return project_points_fill(aabb_corners(bmin, bmax), cam_pos, quat_xyzw, fov_v_deg, width, height)
