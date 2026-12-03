# Tema 01 - Codare JPEG: DCT, cuantizare și codare entropică

from dataclasses import dataclass
from io import BytesIO
from struct import pack

import numpy as np
from PIL import Image
from scipy.fft import dctn


# Tabelul de luminanță din notebookul profesorului, inclusiv valoarea 28.
Q_Y = np.array([
    [16, 11, 10, 16, 24, 40, 51, 61],
    [12, 12, 14, 19, 26, 28, 60, 55],
    [14, 13, 16, 24, 40, 57, 69, 56],
    [14, 17, 22, 29, 51, 87, 80, 62],
    [18, 22, 37, 56, 68, 109, 103, 77],
    [24, 35, 55, 64, 81, 104, 113, 92],
    [49, 64, 78, 87, 103, 121, 120, 101],
    [72, 92, 95, 98, 112, 100, 103, 99],
])
# Tabelul de crominanță din T.81, anexa K.
Q_C = np.array([
    [17, 18, 24, 47, 99, 99, 99, 99],
    [18, 21, 26, 66, 99, 99, 99, 99],
    [24, 26, 56, 99, 99, 99, 99, 99],
    [47, 66, 99, 99, 99, 99, 99, 99],
    [99, 99, 99, 99, 99, 99, 99, 99],
    [99, 99, 99, 99, 99, 99, 99, 99],
    [99, 99, 99, 99, 99, 99, 99, 99],
    [99, 99, 99, 99, 99, 99, 99, 99],
])

# Tabelele Huffman canonice pentru luminanță din anexa K.
# Folosim aceleași tabele DC/AC și pentru Cb, Cr.
DC_COUNTS = bytes([0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0])
DC_SYMBOLS = bytes(range(12))
AC_COUNTS = bytes([0, 2, 1, 3, 3, 2, 4, 3, 5, 5, 4, 4, 0, 0, 1, 125])
AC_SYMBOLS = bytes.fromhex("""
01 02 03 00 04 11 05 12 21 31 41 06 13 51 61 07
22 71 14 32 81 91 a1 08 23 42 b1 c1 15 52 d1 f0
24 33 62 72 82 09 0a 16 17 18 19 1a 25 26 27 28
29 2a 34 35 36 37 38 39 3a 43 44 45 46 47 48 49
4a 53 54 55 56 57 58 59 5a 63 64 65 66 67 68 69
6a 73 74 75 76 77 78 79 7a 83 84 85 86 87 88 89
8a 92 93 94 95 96 97 98 99 9a a2 a3 a4 a5 a6 a7
a8 a9 aa b2 b3 b4 b5 b6 b7 b8 b9 ba c2 c3 c4 c5
c6 c7 c8 c9 ca d2 d3 d4 d5 d6 d7 d8 d9 da e1 e2
e3 e4 e5 e6 e7 e8 e9 ea f1 f2 f3 f4 f5 f6 f7 f8
f9 fa
""")


def zigzag():
    """Construiește ordinea JPEG pe diagonalele blocului."""
    rezultat = []
    for diagonala in range(15):
        indici = range(max(0, diagonala - 7), min(7, diagonala) + 1)
        if diagonala % 2 == 0:
            indici = reversed(indici)
        rezultat.extend(8 * i + diagonala - i for i in indici)
    return np.array(rezultat)


def huffman_canonic(numere, simboluri):
    coduri, valoare, indice = {}, 0, 0
    for lungime, numar in enumerate(numere, start=1):
        for _ in range(numar):
            coduri[simboluri[indice]] = valoare, lungime
            valoare += 1
            indice += 1
        valoare <<= 1
    return coduri


ZIGZAG = zigzag()
DC = huffman_canonic(DC_COUNTS, DC_SYMBOLS)
AC = huffman_canonic(AC_COUNTS, AC_SYMBOLS)


class FluxBiti:
    def __init__(self):
        self.date = bytearray()
        self.valoare = 0
        self.nr_biti = 0

    def scrie(self, valoare, n):
        self.valoare = (self.valoare << n) | valoare
        self.nr_biti += n
        while self.nr_biti >= 8:
            self.nr_biti -= 8
            octet = self.valoare >> self.nr_biti
            self.date.append(octet)
            self.valoare &= (1 << self.nr_biti) - 1
            if octet == 0xFF:
                self.date.append(0x00)  # FF din date nu este marker JPEG.

    def inchide(self):
        if self.nr_biti:
            n = 8 - self.nr_biti
            self.scrie((1 << n) - 1, n)
        return bytes(self.date)


def amplitudine(x):
    n = abs(x).bit_length()
    return (x if x >= 0 else x + (1 << n) - 1), n


def flux_entropic(blocuri):
    """Codare DC diferențială și AC prin numărul de zerouri + Huffman."""
    flux = FluxBiti()
    anterior = [0] * blocuri.shape[1]
    for mcu in blocuri:
        for c, bloc in enumerate(mcu):
            valoare_dc = int(bloc[0])
            biti, n = amplitudine(valoare_dc - anterior[c])
            flux.scrie(*DC[n])
            flux.scrie(biti, n)
            anterior[c] = valoare_dc

            start = 1
            for index in np.flatnonzero(bloc[1:]) + 1:
                k = int(index)
                zerouri = k - start
                while zerouri >= 16:
                    flux.scrie(*AC[0xF0])
                    zerouri -= 16
                biti, n = amplitudine(int(bloc[k]))
                flux.scrie(*AC[16 * zerouri + n])
                flux.scrie(biti, n)
                start = k + 1
            if start < 64:
                flux.scrie(*AC[0])  # EOB: restul coeficienților sunt zero.
    return flux.inchide()


def rgb_la_ycbcr(rgb):
    r, g, b = np.moveaxis(rgb.astype(np.float64), -1, 0)
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128 + (b - y) / 1.772
    cr = 128 + (r - y) / 1.402
    return np.clip(np.rint(np.stack((y, cb, cr), axis=-1)), 0, 255)


@dataclass(frozen=True)
class ImagineDCT:
    h: int
    w: int
    canale: int
    coeficienti: np.ndarray


def pregateste(imagine):
    """Transformă toată imaginea; extensia la multipli de 8 repetă marginea."""
    imagine = np.asarray(imagine)
    if imagine.dtype != np.uint8:
        raise ValueError("Imaginea trebuie să aibă eșantioane uint8.")
    if imagine.ndim == 2:
        canale = imagine.astype(np.float64)[..., None]
    elif imagine.ndim == 3 and imagine.shape[2] == 3:
        canale = rgb_la_ycbcr(imagine)
    else:
        raise ValueError("Se acceptă o imagine gri sau RGB.")
    h, w, c = canale.shape
    if not (1 <= h <= 65535 and 1 <= w <= 65535):
        raise ValueError("Lățimea și înălțimea trebuie să fie în [1, 65535].")

    completat = np.pad(canale, ((0, -h % 8), (0, -w % 8), (0, 0)), mode="edge")
    randuri, coloane = completat.shape[0] // 8, completat.shape[1] // 8
    blocuri = completat.reshape(randuri, 8, coloane, 8, c).transpose(0, 2, 4, 1, 3)
    coef = dctn(blocuri - 128, axes=(-2, -1), norm="ortho")
    return ImagineDCT(h, w, c, coef.reshape(-1, c, 8, 8))


def scaleaza_matricea(matrice, calitate):
    factor = 5000 // calitate if calitate < 50 else 200 - 2 * calitate
    return np.clip((matrice * factor + 50) // 100, 1, 255).astype(np.uint8)


def segment(marker, continut):
    return b"\xff" + bytes([marker]) + pack(">H", len(continut) + 2) + continut


def codifica_jpeg(imagine_dct, calitate=65):
    """Întoarce octeții unui JPEG baseline secvențial, gri sau color 4:4:4."""
    if not isinstance(calitate, (int, np.integer)) or not 1 <= calitate <= 100:
        raise ValueError("Calitatea trebuie să fie un număr întreg în [1, 100].")
    h, w, c, coef = (imagine_dct.h, imagine_dct.w, imagine_dct.canale,
                     imagine_dct.coeficienti)
    q_y = scaleaza_matricea(Q_Y, calitate)
    q_c = scaleaza_matricea(Q_C, calitate)
    q = np.stack((q_y, q_c, q_c)) if c == 3 else q_y[None, ...]
    discret = np.rint(coef / q).astype(np.int32)
    ordonat = discret.reshape(-1, c, 64)[..., ZIGZAG]

    dqt = b"\x00" + q_y.ravel()[ZIGZAG].tobytes()
    if c == 3:
        dqt += b"\x01" + q_c.ravel()[ZIGZAG].tobytes()
    componente = bytes(v for j in range(c) for v in (j + 1, 0x11, min(j, 1)))
    sof = pack(">BHHB", 8, h, w, c) + componente
    dht = b"\x00" + DC_COUNTS + DC_SYMBOLS + b"\x10" + AC_COUNTS + AC_SYMBOLS
    sos = bytes([c]) + bytes(v for j in range(c) for v in (j + 1, 0)) + b"\x00\x3f\x00"
    jfif = b"JFIF\x00" + bytes([1, 1, 0]) + pack(">HHBB", 1, 1, 0, 0)
    return (b"\xff\xd8" + segment(0xE0, jfif) + segment(0xDB, dqt)
            + segment(0xC0, sof) + segment(0xC4, dht) + segment(0xDA, sos)
            + flux_entropic(ordonat) + b"\xff\xd9")


def decodifica_jpeg(payload):
    with Image.open(BytesIO(payload)) as imagine:
        return np.array(imagine)


def mse(original, reconstruit):
    if original.shape != reconstruit.shape:
        raise ValueError("Imaginile trebuie să aibă aceeași formă.")
    diferenta = original.astype(np.float32) - reconstruit.astype(np.float32)
    return float(np.mean(diferenta ** 2, dtype=np.float64))


@dataclass(frozen=True)
class Rezultat:
    calitate: int
    eroare: float
    jpeg: bytes


class PragImposibil(ValueError):
    def __init__(self, prag, minim):
        self.minim = minim
        super().__init__(f"Pragul MSE {prag:g} nu poate fi atins: minimul "
                         f"este {minim.eroare:.6f} (calitate {minim.calitate}).")


def comprima_la_prag(original, prag):
    """Verifică toate calitățile și alege JPEG-ul cel mai mic sub prag."""
    if not np.isfinite(prag) or prag < 0:
        raise ValueError("Pragul MSE trebuie să fie finit și nenegativ.")
    dct = pregateste(original)
    ales = minim = None
    for calitate in range(1, 101):
        jpeg = codifica_jpeg(dct, calitate)
        candidat = Rezultat(calitate, mse(original, decodifica_jpeg(jpeg)), jpeg)
        if minim is None or candidat.eroare < minim.eroare:
            minim = candidat
        if candidat.eroare <= prag:
            criteriu = (len(jpeg), candidat.eroare)
            if ales is None or criteriu < (len(ales.jpeg), ales.eroare):
                ales = candidat
    if ales is None:
        raise PragImposibil(prag, minim)
    return ales
