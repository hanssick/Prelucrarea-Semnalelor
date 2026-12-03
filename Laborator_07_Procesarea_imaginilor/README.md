# Laboratorul 7 – Procesarea imaginilor

Procesarea Semnalelor · FMI, Universitatea din București  
[Notebookul oficial](https://cs.unibuc.ro/~crusu/ps/Procesarea%20Semnalelor%20%28PS%29%20-%20Laborator%2007.ipynb)

## Rulare

Din folderul laboratorului, cu Python 3.12:

```bash
python -m pip install -r requirements.txt
python lab07.py
```

În Spyder poți deschide `lab07.py` și apăsa **Run** după ce ai instalat pachetele în mediul folosit de Spyder. Programul salvează figurile, imaginile reconstruite și valorile numerice în `rezultate_rulare/`. Imaginea sursă este inclusă în `date/`; rularea standard nu necesită internet. Exemplele deja generate sunt în `rezultate/`.

## Exercițiul 1. Imagini și spectre 2D

Folosim o grilă de 64 × 64 de indici întregi. În notația din enunț, $n_1$ este indicele de coloană, iar $n_2$ este indicele de rând. La fel, $m_1$ este frecvența pe orizontală și $m_2$ cea pe verticală. Pentru primele două formule construim imaginea și îi calculăm FFT. Pentru celelalte trei construim spectrul cerut și aplicăm FFT inversă.

| Caz | Imaginea obținută | Spectrul |
|---|---|---|
| 1a | Nulă: argumentul sinusului este $\pi(2n_1+3n_2)$, multiplu întreg de $\pi$. | Toți coeficienții sunt nuli. |
| 1b | Constantă, egală cu 1: sinusul este 0 și cosinusul este 1 pe grila întreagă. | Numai componenta DC, cu valoarea $N^2=4096$. |
| 1c | Benzi orizontale: amplitudinea se schimbă pe verticală. | Perechea $(0,5)$ și $(0,-5)$. |
| 1d | Benzi verticale: amplitudinea se schimbă pe orizontală. | Perechea $(5,0)$ și $(-5,0)$. |
| 1e | Benzi diagonale: intensitatea este constantă dacă suma $n_1+n_2$ rămâne constantă. | Perechea $(5,5)$ și $(-5,-5)$. |

În cazurile 1c–1e, perechea de coeficienți simetrici, fiecare egal cu 1, dă o imagine reală, cu amplitudinea $2/N^2$. De exemplu, pentru 1c obținem $(2/N^2)\cos(2\pi\cdot5 n_2/N)$. Primele două cazuri folosesc formulele exact așa cum sunt scrise; o grilă de coordonate normalizate ar da un alt rezultat.

![Exercițiul 1: imagini și spectre](rezultate/ex01_imagini_spectre.png)

## Exercițiul 2. Compresie la un prag SNR

Am ales pragul de **25 dB**. În spectrul Fourier păstrez frecvențele din discul $f_x^2+f_y^2\leq r^2$ și anulez coeficienții din afara lui. Selecția folosește poziția în frecvență a fiecărui coeficient. Mărimea coeficientului în dB arată amplitudinea, nu cât de înaltă este frecvența.

Am folosit relația lui Parseval să estimez eroarea produsă de coeficienții eliminați. Pornesc de la prima rază care îndeplinește pragul pentru reconstrucția ideală, apoi verific pragul și pe imaginea reconstruită din coeficienții salvați și rotunjită la 8 biți. SNR este definit prin:

$$
\operatorname{SNR}(X,\widehat X)=
10\log_{10}\!\left(\frac{\sum X^2}{\sum(X-\widehat X)^2}\right).
$$

Pentru imaginea ratonului, raza este **0,217585 cicluri/pixel**, iar SNR obținut este **25,00024 dB**. Masca păstrează **116.967 din 786.432** coeficienți ai FFT complete (**14,87%**). În fișierul NPZ salvez numai cei **58.651** coeficienți din semispectrul `rfft2` aflați în mască, împreună cu dimensiunile și raza. Fișierul are **437.926 B**, față de **786.432 B** pentru pixelii necomprimați sau **465.410 B** pentru PNG-ul original. Dimensiunile sunt cele ale acestui exemplu. Detaliile fine se estompează ușor.

![Exercițiul 2: original, reconstrucție și mască](rezultate/ex02_compresie.png)

Spectrul salvat poate fi decodificat independent de fișierul imagine original:

```bash
python lab07.py --decodifica rezultate/ex02_spectru_comprimat.npz
```

## Exercițiul 3. Eliminarea zgomotului

Am adăugat fiecărui pixel un întreg uniform în $[-200,200]$, cu seed 42. Am adunat zgomotul în precizie reală, fără să limitez intrarea filtrului la $[0,255]$; limitarea din figura „Cu zgomot” este doar pentru afișare. Varianța zgomotului este $200\cdot201/3=13.400$.

Folosesc un filtru de tip Wiener în frecvență. Cu FFT ortonormată, varianța zgomotului alb dă același nivel mediu de putere în fiecare bin. Mediez local puterea spectrului observat pe o vecinătate de 9 × 9 și scad nivelul zgomotului. Câștigul filtrului este raportul dintre puterea estimată a semnalului și puterea observată, cu valoare 1 la DC. Coeficienții dominați de zgomot sunt astfel atenuați mai mult. Originalul intră în evaluarea SNR; filtrarea folosește doar imaginea cu zgomot și varianța acestuia.

| Măsurătoare | SNR |
|---|---:|
| Înainte, pe imaginea cu zgomot | 0,739 dB |
| După, pe imaginea reconstruită la 8 biți | 15,177 dB |
| Îmbunătățire | 14,439 dB |

Imaginea devine mai clară, dar rămân zgomot rezidual și mici pierderi de detaliu. Valorile complete sunt în [rezultate.json](rezultate/rezultate.json).

![Exercițiul 3: comparație înainte și după filtrare](rezultate/ex03_eliminare_zgomot.png)

## Verificare și sursa imaginii

```bash
python -m unittest discover -s tests -v
```

Testele verifică spectrele celor cinci cazuri, reconstrucția din NPZ și îmbunătățirea SNR pe imaginea de laborator.

Imaginea inclusă provine din [scipy.datasets.face(gray=True)](https://docs.scipy.org/doc/scipy/reference/generated/scipy.datasets.face.html). Fotografia-sursă este creditată lui [Judy Weggelaar, Pixnio, CC0](https://pixnio.com/fauna-animals/raccoons/raccoon-procyon-lotor).
