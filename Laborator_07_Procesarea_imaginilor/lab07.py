# Laboratorul 7 - Procesarea imaginilor | Exercițiile 1-3

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from scipy.ndimage import uniform_filter


RADACINA = Path(__file__).resolve().parent


def snr_db(original, rezultat):
    """SNR în dB, cu aceeași imagine de referință pentru toate măsurătorile."""
    x = np.asarray(original, dtype=np.float64)
    y = np.asarray(rezultat, dtype=np.float64)
    if x.shape != y.shape:
        raise ValueError("Imaginile trebuie să aibă aceeași formă.")
    semnal = np.sum(x ** 2)
    eroare = np.sum((x - y) ** 2)
    if eroare == 0:
        return np.inf
    return 10 * np.log10(semnal / eroare) if semnal else -np.inf


def pixeli_8_biti(x):
    return np.clip(np.rint(x), 0, 255).astype(np.uint8)


def citeste_imagine(cale):
    if cale == "scipy":
        from scipy.datasets import face

        return face(gray=True)
    with Image.open(cale) as imagine:
        return np.array(imagine.convert("L"))


def cazuri_ex1(n=64):
    if n < 11:
        raise ValueError("Pentru aceste perechi de frecvențe este necesar N ≥ 11.")

    # n1, m1 sunt pe orizontală (coloane), n2, m2 pe verticală (rânduri).
    # Identitățile trigonometrice pe indici întregi evită erorile cu np.pi.
    x1 = np.zeros((n, n))
    x2 = np.ones((n, n))
    cazuri = [
        ("1a · sin(2πn₁ + 3πn₂) = 0", x1, np.fft.fft2(x1)),
        ("1b · sin(4πn₁) + cos(6πn₂) = 1", x2, np.fft.fft2(x2)),
    ]

    for titlu, m1, m2 in [
        ("1c · Perechea (0, ±5)", 0, 5),
        ("1d · Perechea (±5, 0)", 5, 0),
        ("1e · Perechea ±(5, 5)", 5, 5),
    ]:
        y = np.zeros((n, n), dtype=np.complex128)
        y[m2, m1] = y[-m2 % n, -m1 % n] = 1
        cazuri.append((titlu, np.fft.ifft2(y).real, y))
    return cazuri


def raza_patrata(forma, semispectru=False):
    h, w = forma
    fy = np.fft.fftfreq(h)
    fx = np.fft.rfftfreq(w) if semispectru else np.fft.fftfreq(w)
    return fy[:, None] ** 2 + fx[None, :] ** 2


def reconstruieste(forma, raza2, coeficienti):
    masca = raza_patrata(forma, semispectru=True) <= raza2
    if np.count_nonzero(masca) != len(coeficienti):
        raise ValueError("Numărul coeficienților nu corespunde măștii.")
    spectru = np.zeros(masca.shape, dtype=np.complex128)
    spectru[masca] = coeficienti
    return np.fft.irfft2(spectru, s=forma, axes=(0, 1))


def comprima_ex2(original, tinta_db=25.0):
    """Alege o rază trece-jos și păstrează coeficienți din semispectrul rfft2."""
    if not np.isfinite(tinta_db) or not 0 <= tinta_db <= 80:
        raise ValueError("Pragul SNR trebuie să fie între 0 și 80 dB.")
    forma = original.shape
    if not np.any(original):
        return 0.0, np.zeros(1, dtype=np.complex64), original.copy()

    y = np.fft.rfft2(original)
    r2 = raza_patrata(forma, semispectru=True)

    # La rfft2 coloanele interioare au o coloană conjugată omisă.
    # DC și, pentru lățime pară, Nyquist rămân cu ponderea 1.
    ponderi = np.full(y.shape[1], 2)
    ponderi[0] = 1
    if forma[1] % 2 == 0:
        ponderi[-1] = 1
    energii = np.abs(y) ** 2 * ponderi[None, :]
    raze, grupe = np.unique(r2.ravel(), return_inverse=True)
    energie_grupe = np.bincount(grupe.ravel(), weights=energii.ravel())
    # Energia la raze strict mai mari, calculată fără scăderea a două sume mari.
    ramasa = np.r_[np.cumsum(energie_grupe[:0:-1])[::-1], 0.0]
    limita = energie_grupe.sum() * 10 ** (-tinta_db / 10)
    primul = np.flatnonzero(ramasa <= limita)[0]

    # Verificăm imaginea finală, după salvarea coeficienților la complex64
    # și conversia pixelilor la 8 biți. Dacă trebuie, extindem discul.
    for prag in raze[primul:]:
        coef = y[r2 <= prag].astype(np.complex64)
        rezultat = pixeli_8_biti(reconstruieste(forma, prag, coef))
        if snr_db(original, rezultat) >= tinta_db:
            return float(prag), coef, rezultat
    raise RuntimeError("Nu s-a găsit o reconstrucție care să atingă pragul.")


def salveaza_spectru(cale, forma, raza2, coef):
    np.savez_compressed(cale, forma=np.asarray(forma, dtype=np.int32),
                        raza2=raza2, coeficienti=coef)


def citeste_spectru(cale):
    with np.load(cale, allow_pickle=False) as continut:
        forma = tuple(map(int, continut["forma"]))
        return pixeli_8_biti(reconstruieste(forma, float(continut["raza2"]),
                                           continut["coeficienti"]))


def denoising_ex3(original, seed=42, amplitudine=200, vecinatate=9):
    rng = np.random.default_rng(seed)
    zgomot = rng.integers(-amplitudine, amplitudine + 1, original.shape)
    zgomotos = original.astype(np.float64) + zgomot

    # FFT ortonormată: puterea medie a zgomotului este varianța sa
    # în fiecare bin. Mediem puterea local pentru o estimare mai stabilă.
    y = np.fft.fft2(zgomotos, norm="ortho")
    var_zgomot = amplitudine * (amplitudine + 1) / 3
    putere = uniform_filter(np.abs(y) ** 2, size=vecinatate, mode="wrap")
    putere_semnal = np.maximum(putere - var_zgomot, 0)
    castig = np.divide(putere_semnal, putere, out=np.zeros_like(putere),
                       where=putere > 0)
    castig[0, 0] = 1  # Păstrăm media observată.
    refacut = np.fft.ifft2(y * castig, norm="ortho").real
    return zgomotos, pixeli_8_biti(refacut)


def figura_ex1(cale):
    cazuri = cazuri_ex1()
    n = cazuri[0][1].shape[0]
    fig, axe = plt.subplots(5, 2, figsize=(9.0, 14.5), layout="constrained")
    fig.suptitle("Ex. 1 · Imagini și spectre Fourier 2D", fontsize=18)

    for i, (titlu, x, y) in enumerate(cazuri):
        stanga, dreapta = axe[i]
        a = 1 if i < 2 else 2 / n**2
        im = stanga.imshow(x, cmap="gray", vmin=-a, vmax=a, interpolation="nearest")
        stanga.set(title=titlu, xlabel="n₁ · coloane", ylabel="n₂ · rânduri",
                   xticks=[0, 32, 63], yticks=[0, 32, 63])
        fig.colorbar(im, ax=stanga, shrink=0.76, format="%.3g")
        spectru = np.fft.fftshift(np.abs(y))
        rand, col = np.nonzero(spectru)
        dreapta.set(xlim=(-n/2, n/2), ylim=(-n/2, n/2), aspect="equal",
                    xlabel="m₁", ylabel="m₂", title="Spectru centrat · binuri nenule",
                    xticks=[-30, -15, 0, 15, 30], yticks=[-30, -15, 0, 15, 30])
        dreapta.grid(color="#e0e7eb")
        if len(rand):
            dreapta.scatter(col-n//2, rand-n//2, s=38, color="#1a6078", zorder=3)
            dreapta.text(0.98, 0.96, f"|Y| = {spectru[rand[0], col[0]]:g} la vârfuri",
                         ha="right", va="top", fontsize=9, transform=dreapta.transAxes)
        else:
            dreapta.text(0.5, 0.9, "Toți coeficienții sunt nuli", ha="center",
                         va="top", transform=dreapta.transAxes)
    fig.savefig(cale, dpi=145)
    plt.close(fig)


def figura_comparatie(cale, imagini, etichete, antet, masca_frecvente=False):
    fig, axe = plt.subplots(1, 3, figsize=(12, 4), layout="constrained")
    fig.suptitle(antet, fontsize=15)
    for i, (ax, img, titlu) in enumerate(zip(axe, imagini, etichete)):
        ax.set_title(titlu, fontsize=11)
        optiuni = dict(cmap="gray", vmin=0, vmax=255, interpolation="nearest")
        if masca_frecvente and i == 2:
            h, w = img.shape
            fy, fx = [np.fft.fftshift(np.fft.fftfreq(n)) for n in (h, w)]
            limite = (fx[0]-0.5/w, fx[-1]+0.5/w, fy[0]-0.5/h, fy[-1]+0.5/h)
            ax.imshow(img, origin="lower", extent=limite, **optiuni)
            ax.set(xlabel="fₓ [cicluri/pixel]", ylabel="fᵧ [cicluri/pixel]",
                   xticks=[-0.5, 0, 0.5], yticks=[-0.5, 0, 0.5])
        else:
            ax.imshow(img, **optiuni)
            ax.axis("off")
    fig.savefig(cale, dpi=145)
    plt.close(fig)


def laborator(original, output, prag, seed):
    output.mkdir(parents=True, exist_ok=True)
    figura_ex1(output / "ex01_imagini_spectre.png")

    raza2, coef, comprimat = comprima_ex2(original, prag)
    npz = output / "ex02_spectru_comprimat.npz"
    salveaza_spectru(npz, original.shape, raza2, coef)
    comprimat = citeste_spectru(npz)
    Image.fromarray(comprimat).save(output / "ex02_reconstruit.png")
    snr_comp = snr_db(original, comprimat)
    raza = np.sqrt(raza2)
    masca = np.fft.fftshift(raza_patrata(original.shape) <= raza2)
    pastrate = int(np.count_nonzero(masca))
    procent = 100 * pastrate / original.size
    figura_comparatie(
        output / "ex02_compresie.png",
        (original, comprimat, masca.astype(np.uint8) * 255),
        ("Original", f"Reconstruit · SNR {snr_comp:.2f} dB",
         f"Mască trece-jos · {procent:.2f}% din FFT"),
        f"Ex. 2 · Prag SNR {prag:g} dB · Rază {raza:.4f} cicluri/pixel",
        masca_frecvente=True,
    )

    zgomotos, curatat = denoising_ex3(original, seed=seed)
    inainte = snr_db(original, zgomotos)
    dupa = snr_db(original, curatat)
    Image.fromarray(curatat).save(output / "ex03_curatat.png")
    figura_comparatie(
        output / "ex03_eliminare_zgomot.png",
        (original, zgomotos, curatat),
        ("Original", f"Cu zgomot · SNR {inainte:.2f} dB",
         f"După filtru · SNR {dupa:.2f} dB"),
        f"Ex. 3 · Zgomot uniform în [−200, 200] · Câștig SNR {dupa-inainte:+.2f} dB",
    )

    def numar_finit(x):
        if np.isnan(x):
            return None
        return float(x) if np.isfinite(x) else ("inf" if x > 0 else "-inf")

    raport = {
        "forma": list(original.shape),
        "ex2": {
            "prag_snr_db": prag, "snr_db": numar_finit(snr_comp),
            "raza_cicluri_pixel": float(raza), "coeficienti_fft_pastrati": pastrate,
            "coeficienti_fft_total": original.size, "procent_fft_pastrat": procent,
            "coeficienti_complecsi_stocati": int(len(coef)),
            "octeti_npz": npz.stat().st_size, "octeti_pixeli_gri": original.nbytes,
        },
        "ex3": {"seed": seed, "amplitudine_zgomot": 200,
                "snr_inainte_db": numar_finit(inainte), "snr_dupa_db": numar_finit(dupa),
                "castig_db": numar_finit(dupa-inainte)},
    }
    text = json.dumps(raport, indent=2, allow_nan=False)
    (output / "rezultate.json").write_text(text + "\n", encoding="utf-8")
    print(f"Ex. 2: SNR {snr_comp:.3f} dB; păstrați {pastrate}/{original.size} coeficienți FFT.")
    print(f"Ex. 3: SNR {inainte:.3f} dB înainte; {dupa:.3f} dB după filtrare.")
    print(f"Rezultate: {output}")


def main():
    parser = argparse.ArgumentParser(description="Laboratorul 7 - Procesarea imaginilor")
    parser.add_argument("--imagine", default=str(RADACINA / "date" / "raton.png"),
                        help="Cale către o imagine sau «scipy» pentru imaginea din SciPy.")
    parser.add_argument("--iesire", type=Path, default=RADACINA / "rezultate_rulare")
    parser.add_argument("--snr", type=float, default=25.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--decodifica", type=Path, metavar="SPECTRU.NPZ",
                        help="Reconstruiește doar imaginea dintr-un spectru salvat.")
    args = parser.parse_args()
    if args.decodifica:
        args.iesire.mkdir(parents=True, exist_ok=True)
        dst = args.iesire / "imagine_decodificata.png"
        Image.fromarray(citeste_spectru(args.decodifica)).save(dst)
        print(dst)
    else:
        laborator(citeste_imagine(args.imagine), args.iesire, args.snr, args.seed)


if __name__ == "__main__":
    main()
