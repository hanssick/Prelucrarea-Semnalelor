# Tema 01 - Codare JPEG: verificări pentru imaginile și clipul produse

from importlib.util import find_spec
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image
from scipy.fft import idctn

from jpeg_encoder import (
    Q_Y, PragImposibil, codifica_jpeg, comprima_la_prag, decodifica_jpeg,
    mse, pregateste, rgb_la_ycbcr, scaleaza_matricea,
)


class TestJPEG(unittest.TestCase):
    def test_jpeg_gri_cu_margini_incomplete(self):
        original = np.full((19, 11), 230, dtype=np.uint8)
        original[8:, :6] = 45
        pregatit = pregateste(original)
        self.assertEqual(pregatit.coeficienti.shape, (6, 1, 8, 8))
        date = codifica_jpeg(pregatit, 100)
        self.assertEqual(date[:2], b"\xff\xd8")
        self.assertEqual(date[-2:], b"\xff\xd9")
        with Image.open(BytesIO(date)) as im:
            self.assertEqual(im.format, "JPEG")
            self.assertEqual(im.size, (11, 19))
            self.assertEqual(im.mode, "L")
        y = decodifica_jpeg(date)
        self.assertGreater(int(y[-1, -1]), 200)
        np.testing.assert_allclose(y.astype(float), original, atol=2)

    def test_idct_confirma_scrierea_coeficientilor(self):
        rng = np.random.default_rng(42)
        original = rng.integers(0, 256, (16, 24), dtype=np.uint8)
        pregatit = pregateste(original)
        matrice_q = scaleaza_matricea(Q_Y, 65)
        coef = np.rint(pregatit.coeficienti[:, 0] / matrice_q) * matrice_q
        blocuri = idctn(coef, axes=(-2, -1), norm="ortho") + 128
        asteptat = blocuri.reshape(2, 3, 8, 8).transpose(0, 2, 1, 3).reshape(16, 24)
        asteptat = np.clip(np.rint(asteptat), 0, 255)
        decodat = decodifica_jpeg(codifica_jpeg(pregatit, 65))
        np.testing.assert_allclose(decodat, asteptat, atol=2)

    def test_color_jfif_si_reconstructie(self):
        culori = np.array([[[255, 0, 0], [0, 255, 0], [0, 0, 255]]], dtype=np.uint8)
        np.testing.assert_array_equal(rgb_la_ycbcr(culori), [
            [[76, 85, 255], [150, 44, 21], [29, 255, 107]]
        ])
        rgb = np.repeat(np.repeat(culori, 8, axis=0), 8, axis=1)
        date = codifica_jpeg(pregateste(rgb), 100)
        with Image.open(BytesIO(date)) as im:
            self.assertEqual(im.mode, "RGB")
            self.assertEqual(im.layer, [(1, 1, 1, 0), (2, 1, 1, 1), (3, 1, 1, 1)])
        np.testing.assert_allclose(decodifica_jpeg(date).astype(float), rgb, atol=3)

    def test_prag_valabil_si_fisier_minim(self):
        original = np.random.default_rng(9).integers(0, 256, (15, 17), dtype=np.uint8)
        prag = 90
        rezultat = comprima_la_prag(original, prag)
        self.assertEqual(rezultat.eroare, mse(original, decodifica_jpeg(rezultat.jpeg)))
        self.assertLessEqual(rezultat.eroare, prag)
        eligibile = []
        p = pregateste(original)
        for q in range(1, 101):
            jpeg = codifica_jpeg(p, q)
            eroare = mse(original, decodifica_jpeg(jpeg))
            if eroare <= prag:
                eligibile.append((len(jpeg), eroare, q))
        self.assertGreater(len(eligibile), 1)
        self.assertEqual((len(rezultat.jpeg), rezultat.eroare, rezultat.calitate),
                         min(eligibile))
        with self.assertRaises(PragImposibil):
            comprima_la_prag(original, 0)


@unittest.skipUnless(find_spec("imageio_ffmpeg") is not None, "Necesită imageio-ffmpeg")
class TestVideo(unittest.TestCase):
    def test_cadrele_sunt_scrise_fara_recodare(self):
        from tema01 import comprima_video, ruleaza_ffmpeg

        with TemporaryDirectory() as d:
            folder = Path(d)
            originale = []
            for i in range(3):
                rng = np.random.default_rng(i)
                cadru = rng.integers(0, 256, (17, 19, 3), dtype=np.uint8)
                originale.append(cadru)
                Image.fromarray(cadru).save(folder / f"sur_{i:02d}.png")
            sursa, iesire = folder / "sursa.mkv", folder / "iesire.avi"
            ruleaza_ffmpeg("-framerate", "12", "-i", folder / "sur_%02d.png",
                           "-c:v", "ffv1", "-pix_fmt", "bgr0", sursa)
            raport = comprima_video(sursa, iesire, 70)
            self.assertEqual((raport["cadre"], raport["fps"]), (3, 12))
            ruleaza_ffmpeg("-i", iesire, "-c:v", "copy", "-start_number", "0",
                           folder / "extras_%02d.jpg")
            for i, original in enumerate(originale):
                extras = (folder / f"extras_{i:02d}.jpg").read_bytes()
                self.assertEqual(extras, codifica_jpeg(pregateste(original), 70))


if __name__ == "__main__":
    unittest.main()
