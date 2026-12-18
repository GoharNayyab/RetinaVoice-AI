"""Offline smoke tests; no model weights, LiveKit credentials or cloud calls."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from src.retinal_classifier import preprocess


class PreprocessingTests(unittest.TestCase):
    def test_shape_channel_order_and_range(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.png"
            Image.new("RGB", (320, 280), (255, 64, 0)).save(path)
            output = preprocess(path)
            self.assertEqual(output.shape, (1, 3, 256, 256))
            self.assertEqual(output.dtype, np.float32)
            self.assertTrue(output.flags.c_contiguous)
            np.testing.assert_allclose(output[0, :, 128, 128], [0, 64 / 255, 1], atol=1e-6)

    def test_grayscale_image_is_converted(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "synthetic.png"
            Image.new("L", (256, 256), 128).save(path)
            result = preprocess(path)
            self.assertEqual(result.shape, (1, 3, 256, 256))
            np.testing.assert_allclose(result, 128 / 255, atol=1e-6)


if __name__ == "__main__":
    unittest.main()
