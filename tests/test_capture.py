import tempfile
import unittest
import shutil
from field.capture import *


class Capture(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        a = np.random.default_rng(18).integers(0, 255, (80, 120, 3), dtype='u1')
        for i in range(3):
            Image.fromarray(np.roll(a, -i*4, axis=1)).save(self.root/f'{i}.png')

    def test_F02_phone(self):
        a, b, _ = photos(self.root)
        p, rgb = pair(a, b, 200, .1, 12)
        self.assertEqual(p.shape, rgb.shape)
        np.testing.assert_allclose(p[:, 2], 5)
        with self.assertRaises(ValueError):
            pair(a, a, 200, .1, 12)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'optional FFmpeg')
    def test_F03_video(self):
        clip = self.root/'a.mkv'
        subprocess.run(['ffmpeg', '-v', 'error', '-framerate', '2', '-i', str(self.root/'%d.png'),
                        '-c:v', 'ffv1', str(clip)], check=True)
        a, b, _ = video(clip, self.root/'frames')
        p, _ = pair(a, b, 200, .1, 10)
        self.assertGreater(len(p), 5000)
        self.assertAlmostEqual(float(np.median(p[:, 2])), 5.)

    def test_F01_nadir(self):
        from field.camera import aerial
        a, b, _ = photos(self.root)
        p, _ = aerial(a, b, 200, .1, 500000, 4700000, 210, 12)
        np.testing.assert_allclose(p[:, 2], 205)
        self.assertGreater(p[0, 1], 4700000)

    def test_local_splat_pipeline(self):
        from field.scene import main
        from unittest.mock import patch
        a, b, _ = photos(self.root)
        p, rgb = pair(a, b, 200, .1, 12)
        source = self.root/'camera.npz'
        data = self.root/'view.splat'
        out = self.root/'preview.png'
        np.savez(source, xyz=p[::25], rgb=rgb[::25])
        with patch('sys.argv', ['scene', 'seed', str(source), str(data)]):
            main()
        with patch('sys.argv', ['scene', 'preview', str(data), str(out)]):
            main()
        with Image.open(out) as image:
            self.assertGreater(np.array(image).max(), 0)

    def test_training_fails_closed(self):
        from field.scene import train
        from unittest.mock import patch
        with patch('field.scene.subprocess.run') as run:
            with self.assertRaises(ValueError):
                train(self.root, self.root/'models')
            self.assertEqual(run.call_count, 1)
