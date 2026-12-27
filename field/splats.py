"""Small CPU reference viewer for binary 32-byte .splat records."""
import numpy as np
from scipy.spatial.transform import Rotation


def render(blob, camera, focal, width=800, height=600):
    """Positive camera Z is forward. Camera is a 3x4 rigid world-to-camera transform."""
    if not 0 < len(blob) <= 32*100000 or len(blob)%32:
        raise ValueError('invalid splat file')
    if not 1 <= width <= 2048 or not 1 <= height <= 2048 or not 0 < focal < 100000:
        raise ValueError('invalid viewport')
    raw = np.frombuffer(blob, 'u1').reshape(-1, 32)
    xyz_scale = raw[:, :24].copy().view('<f4').astype(float)
    scales = xyz_scale[:, 3:]
    if not np.isfinite(xyz_scale).all() or (scales <= 0).any():
        raise ValueError('invalid coordinates')
    q = (raw[:, 28:].astype(float)-128)/128
    frame = Rotation.from_quat(q[:, [1, 2, 3, 0]]).as_matrix()
    camera = np.asarray(camera, float)
    r = camera[:, :3]
    pos = xyz_scale[:, :3] @ r.T + camera[:, 3]
    axes = (r @ frame)*scales[:, None, :]
    image = np.zeros((height, width, 3))
    for i in pos[:, 2].argsort()[::-1]:
        x, y, z = pos[i]
        if z <= .001:
            continue
        u, v = x*focal/z+width/2, y*focal/z+height/2
        J = (focal/z)*np.array([[1, 0, -x/z], [0, 1, -y/z]])
        a = J @ axes[i]
        cov = a @ a.T + .3*np.eye(2)
        radius = min(64, int(3*np.sqrt(np.trace(cov)))+1)
        x0, x1 = max(0, int(u)-radius), min(width, int(u)+radius+1)
        y0, y1 = max(0, int(v)-radius), min(height, int(v)+radius+1)
        if x0 >= x1 or y0 >= y1:
            continue
        sy, sx = np.mgrid[y0:y1, x0:x1]
        delta = np.stack((sx-u, sy-v), axis=-1)
        dist = ((delta @ np.linalg.inv(cov))*delta).sum(-1)
        alpha = (raw[i, 27]/255 * np.exp(-.5*dist))[..., None]
        patch = image[y0:y1, x0:x1]
        patch += alpha * (raw[i, 24:27]-patch)
    return image.round().astype('u1')
