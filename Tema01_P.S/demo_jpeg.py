# Tema 01 - Codare JPEG: demonstrație reproductibilă

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from jpeg_encoder import decodifica_jpeg


def imagine_de_test(w, h, deplasare=0):
    """Gradient, textură fină și contururi; fără imagini externe."""
    y, x = np.indices((h, w))
    faza = 2 * np.pi * deplasare / 24
    r = 30 + 180 * x / (w - 1) + 22 * np.sin(y / 6 + faza)
    g = 62 + 135 * y / (h - 1) + 22 * np.sin((x + y) / 8 - faza)
    b = 128 + 56 * np.cos(x / 14 - faza) - 25 * np.sin(y / 8)
    rng = np.random.default_rng(140 + deplasare)
    pixeli = np.stack((r, g, b), axis=-1) + rng.normal(0, 3, (h, w, 1))
    img = Image.fromarray(np.uint8(np.clip(pixeli, 0, 255)))
    desen = ImageDraw.Draw(img)
    centru = (w * (0.50 + 0.22 * np.sin(faza)), h * 0.40)
    cx, cy = centru
    raza = h * 0.19
    desen.ellipse((cx-raza, cy-raza, cx+raza, cy+raza), fill=(247, 185, 50),
                  outline=(252, 245, 220), width=3)
    desen.rectangle((12, int(0.67*h), int(0.31*w), h-12), fill=(18, 123, 111))
    desen.line((5, h-18, w-4, h//3), fill=(251, 237, 228), width=3)
    return img


def desen_comparatie(panouri, cale):
    w, h = 352, 245
    canava = Image.new("RGB", (3 * w, 2 * h + 55), "#eef3f6")
    desen = ImageDraw.Draw(canava)
    try:
        antet = ImageFont.truetype("DejaVuSans-Bold.ttf", 23)
        font = ImageFont.truetype("DejaVuSans.ttf", 15)
    except OSError:
        antet = font = ImageFont.load_default()
    desen.text((14, 14), "Tema 01 | Codare JPEG", fill="#172b3b", font=antet)
    for i, (titlu, pixeli) in enumerate(panouri):
        px, py = (i % 3) * w + 10, (i // 3) * h + 50
        desen.rounded_rectangle((px, py, px+w-10, py+h-9), radius=9, fill="white")
        img = Image.fromarray(pixeli).convert("RGB")
        img = redimensioneaza(img, (w-30, h-43))
        canava.paste(img, (px + (w-10-img.width)//2, py+29))
        desen.text((px+11, py+7), titlu, fill="#223a4a", font=font)
    canava.save(cale)


def redimensioneaza(img, dim):
    scale = min(dim[0] / img.width, dim[1] / img.height)
    return img.resize((round(img.width*scale), round(img.height*scale)),
                      Image.Resampling.NEAREST)


def ruleaza_demo(iesire):
    from tema01 import comprima_imagine, comprima_video, raport_imagine, ruleaza_ffmpeg

    iesire = Path(iesire).resolve()
    iesire.mkdir(parents=True, exist_ok=True)
    imagine = imagine_de_test(191, 133)
    gri = np.array(imagine.convert("L"))
    rgb = np.array(imagine)
    Image.fromarray(gri).save(iesire / "original_gri.png")
    imagine.save(iesire / "original_color.png")

    prag = 25.0
    r1 = comprima_imagine(gri, 65)
    r2 = comprima_imagine(rgb, 65)
    r3 = comprima_imagine(rgb, prag=prag)
    for nume, rezultat in [("gri_q65.jpg", r1), ("color_q65.jpg", r2),
                           ("color_prag_mse25.jpg", r3)]:
        (iesire / nume).write_bytes(rezultat.jpeg)

    gri_jpeg = decodifica_jpeg(r1.jpeg)
    diferenta = np.abs(gri.astype(np.int16) - gri_jpeg.astype(np.int16))
    desen_comparatie([
        ("1. Original gri", gri),
        (f"JPEG gri | MSE {r1.eroare:.2f}", gri_jpeg),
        ("Eroarea absoluta x4", np.clip(diferenta * 4, 0, 255).astype(np.uint8)),
        ("2. Original RGB", rgb),
        (f"JPEG color | MSE {r2.eroare:.2f}", decodifica_jpeg(r2.jpeg)),
        (f"3. Prag 25 | q={r3.calitate} | MSE {r3.eroare:.2f}", decodifica_jpeg(r3.jpeg)),
    ], iesire / "comparatie.png")

    original_video = iesire / "clip_original.mkv"
    with TemporaryDirectory() as tmp:
        sursa = Path(tmp)
        for i in range(24):
            imagine_de_test(161, 113, i).save(sursa / f"sursa_{i:03d}.png")
        ruleaza_ffmpeg("-framerate", "12", "-start_number", "0",
                       "-i", sursa / "sursa_%03d.png", "-c:v", "ffv1",
                       "-pix_fmt", "bgr0", original_video)

    video = comprima_video(original_video, iesire / "clip_mjpeg.avi", calitate=60)
    raport = {
        "gri": raport_imagine(gri, r1),
        "color": raport_imagine(rgb, r2),
        "prag": dict(raport_imagine(rgb, r3), prag_mse=prag),
        "video": dict(video, octeti_sursa=original_video.stat().st_size),
    }
    (iesire / "rezultate.json").write_text(json.dumps(raport, indent=2) + "\n",
                                          encoding="utf-8")
    print(f"Exemplele au fost scrise în {iesire}")
