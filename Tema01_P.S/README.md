# Tema 01 – Codare JPEG

Procesarea Semnalelor · FMI, Universitatea din București  
[Enunțul oficial și notebookul de pornire](https://cs.unibuc.ro/~crusu/ps/ps-tema-01.ipynb)

Programul scrie fișiere **JPEG baseline** alb-negru și color. Poate alege setarea de cuantizare după un prag MSE și poate comprima separat fiecare cadru al unui clip, cu ieșire MJPEG într-un fișier AVI. DCT, cuantizarea și scrierea JPEG se fac în codul Python. Pillow citește imaginile și decodează JPEG-urile pentru verificare. FFmpeg citește sursa video și pune cadrele JPEG produse de program în containerul AVI.

## Rulare

Din folderul proiectului, cu Python 3.12:

```bash
python -m pip install -r requirements.txt
python tema01.py
```

A doua comandă generează demonstrația completă în folderul `rezultate_demo/`. În Spyder, după instalarea pachetelor în mediul folosit de Spyder, poți deschide `tema01.py` și apăsa **Run**. Exemplele deja generate sunt în `exemple/`.

Comenzi separate pentru cele patru cerințe:

```bash
python tema01.py imagine exemple/original_gri.png rezultate_demo/gri.jpg --calitate 65
python tema01.py imagine exemple/original_color.png rezultate_demo/color.jpg --calitate 65
python tema01.py imagine exemple/original_color.png rezultate_demo/prag.jpg --mse 25
python tema01.py video exemple/clip_original.mkv rezultate_demo/clip.avi --calitate 60
```

Pentru imaginea `ascent` din notebookul profesorului, prima descărcare prin SciPy necesită internet:

```bash
python tema01.py imagine ascent rezultate_demo/ascent.jpg --calitate 65
```

## Rezolvarea cerințelor

**1. Toate blocurile imaginii.** Imaginea se împarte în blocuri de 8 × 8. Dacă o dimensiune nu este multiplu de 8, copiem ultimul rând sau ultima coloană până la marginea blocului; JPEG-ul păstrează dimensiunile originale. Scădem 128 din eșantioane, aplicăm DCT-II ortonormată și cuantizăm:

$$
D = \operatorname{DCT}_2(B-128),
\qquad
C_{uv} = \operatorname{round}\!\left(\frac{D_{uv}}{Q_{uv}}\right).
$$

Începem cu matricea de luminanță din notebook. `--calitate` o scalează: la calitate 50 folosim valorile de bază; o calitate mai mare folosește pași mai mici de cuantizare. Citim coeficienții în zigzag, codăm diferențial termenii DC și folosim coduri pentru lungimile șirurilor de zerouri la AC, urmate de Huffman. Scriem fluxul binar și tabelele necesare într-un JPEG care se poate deschide cu un decodor obișnuit. La decodare, coeficienții se înmulțesc cu pasul de cuantizare, apoi se aplică DCT inversă și se readaugă 128.

**2. Imagini color.** Convertim explicit RGB în Y′CbCr. Folosim matricea de luminanță pe Y′ și o matrice de crominanță pe Cb și Cr. Păstrăm toate cele trei canale la rezoluția inițială (4:4:4).

**3. Prag MSE.** Refacem doar cuantizarea și codarea pentru calitățile întregi de la 1 la 100; calculăm DCT o singură dată. Comparăm pixelii din JPEG-ul decodat cu originalul, în tonuri de gri sau în RGB după caz. Pentru RGB facem media pe toți pixelii și pe toate cele trei canale. Alegem fișierul cel mai mic dintre cele cu **MSE ≤ prag**; la dimensiuni egale preferăm eroarea mai mică. Dacă pragul nu poate fi atins, programul afișează MSE-ul minim găsit și nu scrie un rezultat care încalcă pragul.

**4. Video.** Citim cadrele în ordine, comprimăm fiecare cadru ca imagine RGB și punem cadrele JPEG în AVI fără recodare. Pentru clipul cu rată constantă, păstrăm rata cadrelor. Ieșirea nu include audio; metoda nu folosește predicție între cadre. Opțiunea `--cadre N` permite testarea pe primele N cadre.

## Rezultate și observații

![Imaginea originală și reconstrucțiile JPEG](exemple/comparatie.png)

| Exemplu | Calitate | MSE | Dimensiune |
|---|---:|---:|---:|
| Gri, 191 × 133 | 65 | 22,7802 | 2.734 B |
| Color, 191 × 133 | 65 | 39,3126 | 4.842 B |
| Color, prag MSE 25 | 80 | 24,0310 | 6.792 B |
| Clip MJPEG, 161 × 113, 24 cadre la 12 fps | 60 | 52,5118 (media pe cadre) | 94.910 B |

La pragul 25, imaginea color are o eroare mai mică decât la calitatea 65, cu prețul unui fișier mai mare. Harta de eroare pentru imaginea gri arată diferențe mai ales în vecinătatea contururilor. Pentru clip, sursa de test este un fișier FFV1 fără pierderi de 425.856 B. Comparația se referă la acest clip, nu la orice format video de intrare. Dimensiunile din tabel sunt ale fișierelor scrise, inclusiv antetele. MSE se calculează în unități de intensitate la pătrat.

Imaginile și clipul din `exemple/` sunt generate de `demo_jpeg.py`. Datele numerice sunt în [exemple/rezultate.json](exemple/rezultate.json). Poți deschide [clipul MJPEG](exemple/clip_mjpeg.avi) într-un player local.

## Verificare

```bash
python -m unittest discover -s tests -v
```

Testele verifică marginile care nu acoperă un bloc întreg, reconstrucția coeficienților, conversia color, alegerea fișierului sub prag și păstrarea octeților fiecărui cadru JPEG în AVI. Pentru detaliile formatului am folosit [ITU-T T.81](https://www.itu.int/rec/T-REC-T.81) și [specificația JFIF](https://www.w3.org/Graphics/JPEG/jfif3.pdf).
