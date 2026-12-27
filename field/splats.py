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


def generate(xyz, rgb, opacity=.85):
    """Initialize isotropic Gaussian scales from local point spacing, without training."""
    from scipy.spatial import cKDTree
    xyz = np.asarray(xyz, float)
    rgb = np.asarray(rgb)
    if xyz.shape != (len(xyz), 3) or not 2 <= len(xyz) <= 100000 or rgb.shape != xyz.shape:
        raise ValueError('need 2 to 100000 colored points')
    if not 0 < opacity <= 1 or rgb.dtype != np.uint8 or np.max(np.abs(xyz)) > 1e8:
        raise ValueError('bad splat attributes')
    dist, _ = cKDTree(xyz).query(xyz, k=min(5, len(xyz)))
    sigma = np.maximum(1e-6, .65*np.median(dist[:, 1:], axis=1))
    raw = np.empty((len(xyz), 32), 'u1')
    raw[:, :12] = np.ascontiguousarray(xyz, '<f4').view('u1')
    raw[:, 12:24] = np.repeat(sigma[:, None], 3, axis=1).astype('<f4').view('u1')
    raw[:, 24:27] = rgb
    raw[:, 27:] = [round(opacity*255), 255, 128, 128, 128]
    return raw.tobytes()
