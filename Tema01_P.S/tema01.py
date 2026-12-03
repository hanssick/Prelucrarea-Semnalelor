# Tema 01 - Codare JPEG: programul principal (cerințele 1-4)

import argparse
from contextlib import closing
from itertools import islice
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageOps

from jpeg_encoder import (
    Rezultat, codifica_jpeg, comprima_la_prag, decodifica_jpeg, mse, pregateste,
)

RADACINA = Path(__file__).resolve().parent


def citeste_imagine(sursa):
    if sursa == "ascent":
        from scipy.datasets import ascent

        return ascent().astype(np.uint8)
    with Image.open(sursa) as original:
        original = ImageOps.exif_transpose(original)
        return np.array(original.convert("L" if original.mode in ("1", "L") else "RGB"))


def comprima_imagine(original, calitate=65, prag=None):
    if prag is not None:
        return comprima_la_prag(original, prag)
    jpeg = codifica_jpeg(pregateste(original), calitate)
    return Rezultat(calitate, mse(original, decodifica_jpeg(jpeg)), jpeg)


def ruleaza_ffmpeg(*argumente):
    import imageio_ffmpeg

    comanda = [imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner",
               "-loglevel", "error", "-nostdin", "-y", *map(str, argumente)]
    rezultat = subprocess.run(comanda, capture_output=True, text=True, check=False)
    if rezultat.returncode != 0:
        raise RuntimeError(rezultat.stderr.strip() or "FFmpeg nu a putut procesa fișierul.")


def comprima_video(sursa, iesire, calitate=65, limita=None):
    import imageio_ffmpeg

    sursa, iesire = Path(sursa).resolve(), Path(iesire).resolve()
    if not sursa.is_file():
        raise FileNotFoundError(f"Nu găsesc clipul: {sursa}")
    if iesire == sursa or iesire.suffix.lower() != ".avi":
        raise ValueError("Alege un fișier .avi de ieșire separat de sursă.")
    if limita is not None and limita < 1:
        raise ValueError("Limita de cadre trebuie să fie cel puțin 1.")
    iesire.parent.mkdir(parents=True, exist_ok=True)

    cadre = octeti = 0
    suma_mse = 0.0
    with TemporaryDirectory(dir=iesire.parent) as tmp:
        temp = Path(tmp)
        flux = imageio_ffmpeg.read_frames(str(sursa), pix_fmt="rgb24",
                                          output_params=["-map", "0:v:0",
                                                         "-fps_mode", "passthrough"])
        with closing(flux):
            meta = next(flux)
            w, h = meta["size"]
            fps = meta["fps"]
            if not np.isfinite(fps) or fps <= 0:
                raise ValueError("Nu am putut determina frecvența cadrelor.")
            for date in islice(flux, limita):
                rgb = np.frombuffer(date, dtype=np.uint8).reshape(h, w, 3)
                rezultat = comprima_imagine(rgb, calitate)
                (temp / f"cadru_{cadre:06d}.jpg").write_bytes(rezultat.jpeg)
                cadre += 1
                octeti += len(rezultat.jpeg)
                suma_mse += rezultat.eroare

        if cadre == 0:
            raise ValueError("Fișierul nu conține cadre video.")
        avi = temp / "rezultat.avi"
        ruleaza_ffmpeg("-f", "image2", "-framerate", str(fps), "-start_number", "0",
                       "-i", temp / "cadru_%06d.jpg", "-map", "0:v:0",
                       "-an", "-c:v", "copy", "-f", "avi", avi)
        avi.replace(iesire)

    return {
        "cadre": cadre, "fps": fps, "latime": w, "inaltime": h,
        "calitate": calitate, "mse_mediu": suma_mse / cadre,
        "octeti_cadre_jpeg": octeti, "octeti_avi": iesire.stat().st_size,
    }


def raport_imagine(original, rezultat):
    return {
        "forma": list(original.shape), "calitate": rezultat.calitate,
        "mse": rezultat.eroare, "octeti_jpeg": len(rezultat.jpeg),
        "octeti_pixeli": original.nbytes,
        "raport_pixeli_jpeg": original.nbytes / len(rezultat.jpeg),
    }


def int_positiv(s):
    numar = int(s)
    if numar <= 0:
        raise argparse.ArgumentTypeError("Este necesar un întreg pozitiv.")
    return numar


def calitate_jpeg(s):
    numar = int_positiv(s)
    if numar > 100:
        raise argparse.ArgumentTypeError("Calitatea maximă este 100.")
    return numar


def main():
    parser = argparse.ArgumentParser(description="Tema 01 - Codare JPEG")
    mod = parser.add_subparsers(dest="mod", required=True)

    foto = mod.add_parser("imagine", help="Comprimă o imagine în format JPEG.")
    foto.add_argument("sursa", help="Cale către o imagine sau «ascent» (SciPy).")
    foto.add_argument("iesire", type=Path, help="Numele fișierului .jpg/.jpeg.")
    reglaj = foto.add_mutually_exclusive_group()
    reglaj.add_argument("--calitate", type=calitate_jpeg, default=65)
    reglaj.add_argument("--mse", type=float, help="Pragul maxim MSE.")

    video = mod.add_parser("video", help="Comprimă un clip în format MJPEG/AVI.")
    video.add_argument("sursa", type=Path)
    video.add_argument("iesire", type=Path)
    video.add_argument("--calitate", type=calitate_jpeg, default=65)
    video.add_argument("--cadre", type=int_positiv, help="Procesează doar primele N cadre.")

    demo = mod.add_parser("demo", help="Regenerează exemplele și comparațiile.")
    demo.add_argument("--iesire", type=Path, default=RADACINA / "rezultate_demo")
    args = parser.parse_args(sys.argv[1:] or ["demo"])

    try:
        if args.mod == "demo":
            from demo_jpeg import ruleaza_demo

            ruleaza_demo(args.iesire)
        elif args.mod == "imagine":
            if args.iesire.suffix.lower() not in (".jpg", ".jpeg"):
                raise ValueError("Alege un fișier de ieșire cu extensia .jpg sau .jpeg.")
            if args.sursa != "ascent" and Path(args.sursa).resolve() == args.iesire.resolve():
                raise ValueError("Fișierul de ieșire trebuie să fie diferit de sursă.")
            original = citeste_imagine(args.sursa)
            rezultat = comprima_imagine(original, args.calitate, args.mse)
            args.iesire.parent.mkdir(parents=True, exist_ok=True)
            args.iesire.write_bytes(rezultat.jpeg)
            raport = raport_imagine(original, rezultat)
            print(f"{args.iesire}: {raport['octeti_jpeg']} octeți, "
                  f"calitate {raport['calitate']}, MSE {raport['mse']:.4f}, "
                  f"raport pixeli necomprimați/JPEG {raport['raport_pixeli_jpeg']:.2f}×")
        else:
            raport = comprima_video(args.sursa, args.iesire, args.calitate, args.cadre)
            print(f"{args.iesire}: {raport['cadre']} cadre la {raport['fps']:g} fps, "
                  f"{raport['octeti_avi']} octeți, MSE mediu {raport['mse_mediu']:.4f}")
    except (ValueError, OSError, RuntimeError) as eroare:
        parser.exit(1, f"Eroare: {eroare}\n")


if __name__ == "__main__":
    main()
