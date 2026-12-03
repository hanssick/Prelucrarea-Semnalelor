# Laboratorul 7 - Verificări numerice

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from lab07 import (
    RADACINA, cazuri_ex1, citeste_imagine, citeste_spectru, comprima_ex2,
    denoising_ex3, raza_patrata, salveaza_spectru, snr_db,
)


class TestLaborator07(unittest.TestCase):
    def test_spectrele_sunt_conforme_cu_formulele(self):
        n = 64
        n2, n1 = np.indices((n, n))
        cazuri = cazuri_ex1(n)
        _, x1, y1 = cazuri[0]
        _, x2, y2 = cazuri[1]
        np.testing.assert_array_equal(x1, np.zeros((n, n)))
        np.testing.assert_array_equal(x2, np.ones((n, n)))
        self.assertEqual(np.count_nonzero(y1), 0)
        self.assertEqual(np.count_nonzero(y2), 1)
        self.assertEqual(y2[0, 0], n**2)
        for (_, x, y), (a, b) in zip(cazuri[2:], ((0, 5), (5, 0), (5, 5))):
            asteptat = (2 / n**2) * np.cos(2 * np.pi * (a*n1 + b*n2) / n)
            np.testing.assert_allclose(x, asteptat, atol=1e-16)
            np.testing.assert_allclose(np.fft.fft2(x), y, atol=1e-12)

    def test_filtrul_alege_frecventa_si_salveaza_corect(self):
        n2, n1 = np.indices((32, 33))
        banda_joasa = 128 + np.rint(30 * np.cos(2*np.pi*n1 / 33))
        original = (banda_joasa + 8*(-1)**n2).astype(np.uint8)
        prag = 24
        r2, coef, reconstruit = comprima_ex2(original, prag)
        self.assertLess(r2, 0.25)
        self.assertGreaterEqual(r2, (1/33)**2)
        self.assertGreaterEqual(snr_db(original, reconstruit), prag)
        self.assertGreater(snr_db(original, reconstruit), snr_db(original, np.full(original.shape, 128)))
        self.assertLess(len(coef), raza_patrata(original.shape, semispectru=True).size)
        np.testing.assert_allclose(reconstruit, banda_joasa, atol=1)
        with TemporaryDirectory() as d:
            cale = Path(d) / "spectru.npz"
            salveaza_spectru(cale, original.shape, r2, coef)
            np.testing.assert_array_equal(citeste_spectru(cale), reconstruit)

    def test_zgomot_si_castig_snr_pe_imaginea_laboratorului(self):
        original = citeste_imagine(RADACINA / "date" / "raton.png")
        zgomotos, filtrat = denoising_ex3(original)
        zgomot = zgomotos - original
        self.assertGreaterEqual(zgomot.min(), -200)
        self.assertLessEqual(zgomot.max(), 200)
        self.assertLess(zgomotos.min(), 0)
        self.assertGreater(zgomotos.max(), 255)
        self.assertGreater(snr_db(original, filtrat) - snr_db(original, zgomotos), 10)


if __name__ == "__main__":
    unittest.main()
