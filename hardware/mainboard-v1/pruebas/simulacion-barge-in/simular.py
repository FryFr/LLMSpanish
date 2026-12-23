#!/usr/bin/env python3
"""Simula la prueba de barge-in con el AFE real de ESP-SR dentro de QEMU. Guia: README.md

    python simular.py             todos los casos
    python simular.py eco60 thd8  solo esos
    python simular.py --lista     nombres y parametros

Crea audio sintetico (robot, usuario, sala y eco), lo pone en la flash emulada y mide el VAD.
"""
import base64
import json
import re
import shutil
import subprocess
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
ROBOT = AQUI.parent / "prueba-barge-in" / "main" / "voz.raw"
VOCES, CORRIDAS, BUILD = AQUI / "voces", AQUI / "corridas", AQUI / "build"
FS, BLOQUE = 16000, 512
ARRANQUE = 12 * FS      # no se cuenta: el cancelador se esta adaptando
LIMITE_S = 170          # por caso
EN_PARALELO = 5

# eco y voz: dB SPL a 1 m. dist: metros entre parlante y microfono. nolin: distorsion del parlante.
# err: muestras que se atrasa la referencia (el firmware la adelanta 32). solo: el usuario calla.
CASOS = {
    "silencio": dict(eco=None),
    "sin_aec": dict(aec=0, err=0, solo=True, seg=60),
    "eco60": dict(),
    "eco60_s3": dict(sem=3),
    "eco60_solo": dict(solo=True),
    "eco60_solo2": dict(solo=True, sem=2),
    "eco70": dict(eco=70),
    "lejos": dict(dist=0.2),
    "thd1": dict(nolin=0.3),
    "thd1_solo": dict(nolin=0.3, solo=True, sem=2),
    "thd5": dict(nolin=0.7),
    "thd5_solo": dict(nolin=0.7, solo=True, sem=2),
    "thd8": dict(nolin=1.0),
    "thd8_solo": dict(nolin=1.0, solo=True, sem=2),
    "thd14": dict(nolin=1.5),
    "thd14_solo": dict(nolin=1.5, solo=True, sem=2),
    "ref_justa": dict(err=0),
    "ref_tarde_2ms": dict(err=32),
    "ref_tarde_10ms": dict(err=160),
}
BASE = dict(eco=60, voz=60, dist=0.08, nolin=0, err=-32, aec=1, solo=False, seg=100, sem=1)

FRASES = ["Para", "Espera un momento", "Oye Michi", "No, otra cosa", "Cállate por favor",
          "Mejor dime la hora", "Eso no era", "Ya entendí, gracias"]
HABLANTES = ["Mónica", "Reed (Spanish (Mexico))"]


def crear_voces():
    VOCES.mkdir(exist_ok=True)
    for i, (f, h) in enumerate((f, h) for f in FRASES for h in HABLANTES):
        wav = VOCES / f"u{i}.wav"
        if not wav.exists():
            aiff = wav.with_suffix(".aiff")
            subprocess.run(["say", "-v", h, "-o", aiff, f], check=True)
            subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", aiff, wav], check=True)
            aiff.unlink()


def rms_activo(x):
    e = (x[:len(x) // 320 * 320].reshape(-1, 320) ** 2).mean(1)
    return np.sqrt(e[e > e.max() * 1e-3].mean())


def amplitud(spl):
    """RMS digital en el microfono. INMP441: un seno de 94 dB SPL da -26 dBFS de pico. Mas 12 dB digitales."""
    return 10 ** ((-26 - 3.01 + (spl - 94) + 12) / 20)


def sala(r, dist, rt60=0.35):
    """Sonido directo mas una reverberacion con la misma energia que el directo a 1 m."""
    n = int(rt60 * FS)
    h = r.standard_normal(n) * 10 ** (-3 * np.arange(n) / FS / rt60)
    h[:int(.003 * FS)] = 0
    h /= np.sqrt((h ** 2).sum())
    h[int(dist / 343 * FS)] += 1 / dist
    return h


def filtrar(x, h):
    n = 1 << (len(x) + len(h)).bit_length()
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(h, n), n)[:len(x)]


def crear_audio(c):
    """Devuelve microfono, referencia, (inicio, fin) de cada frase y THD del parlante."""
    r = np.random.default_rng(c["sem"])
    n = int(c["seg"] * FS)
    ref = np.resize(np.fromfile(ROBOT, "<i2") / 32768, n) * 10 ** (-6 / 20)
    if c["eco"] is None:
        ref = ref * 0
    y, thd, k = ref, 0.0, c["nolin"]
    if k:
        def parlante(x):
            return np.tanh(k * x + .15 * k) - np.tanh(.15 * k)
        y = parlante(ref / np.abs(ref).max())
        y = y - y.mean()
        s = np.abs(np.fft.rfft(parlante(np.sin(2 * np.pi * 100 * np.arange(FS) / FS))))
        thd = float(np.sqrt((s[200:1001:100] ** 2).sum()) / s[100])
    mic = np.zeros(n)
    if c["eco"] is not None:
        mic += filtrar(y / rms_activo(y) * amplitud(c["eco"]), sala(r, c["dist"]))
    marcas = []
    if not c["solo"]:
        h = sala(r, 1.0)
        t = 2.5
        while True:
            with wave.open(str(VOCES / f"u{len(marcas) % 16}.wav")) as w:
                u = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768
            ok = np.where(np.abs(u) > .02 * np.abs(u).max())[0]
            u = u[ok[0]:ok[-1] + 1]
            i = int(t * FS)
            if i + len(u) + FS > n:
                break
            s = np.zeros(len(u) + 4000)
            s[:len(u)] = u / rms_activo(u) * amplitud(c["voz"])
            s = filtrar(s, h)[:n - i]
            mic[i:i + len(s)] += s
            marcas.append((i, i + len(u)))
            t += len(u) / FS + 2.6 + r.random() * .8
    mic += r.standard_normal(n) * amplitud(33)      # 61 dBA de SNR
    ref = np.roll(ref, c["err"])

    def cuantizar(x):
        return np.clip(np.round(x * 32768), -32768, 32767).astype("<i2")
    return cuantizar(mic), cuantizar(ref), marcas, thd


def buscar_qemu():
    q = shutil.which("qemu-system-xtensa")
    todos = sorted(Path.home().glob(".espressif/tools/qemu-xtensa/*/qemu/bin/qemu-system-xtensa"))
    if not q and not todos:
        sys.exit("Falta QEMU: python $IDF_PATH/tools/idf_tools.py install qemu-xtensa")
    return q or str(todos[-1])


def correr(nombre, c, qemu):
    mic, ref, marcas, thd = crear_audio(c)
    flash = bytearray(b"\xff" * (16 << 20))
    audio = b"BRG1" + np.array([len(mic), c["aec"]], "<u4").tobytes() + np.stack([mic, ref], 1).tobytes()
    assert len(audio) <= 0x900000, "no cabe en la particion audio"
    partes = [(0x0, "bootloader/bootloader.bin"), (0x8000, "partition_table/partition-table.bin"),
              (0x10000, "simulacion_barge_in.bin"), (0x310000, "srmodels/srmodels.bin")]
    for pos, datos in [(p, (BUILD / a).read_bytes()) for p, a in partes] + [(0x700000, audio)]:
        flash[pos:pos + len(datos)] = datos
    img, log = CORRIDAS / f"{nombre}.flash", CORRIDAS / f"{nombre}.log"
    img.write_bytes(flash)
    log.write_text("")
    q = subprocess.Popen(
        [qemu, "-display", "none", "-machine", "esp32s3", "-m", "8M",
         "-global", "driver=ssi_psram,property=is_octal,value=true",
         "-drive", f"file={img},if=mtd,format=raw", "-serial", f"file:{log}", "-monitor", "none"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        t0 = time.time()
        while time.time() - t0 < LIMITE_S and q.poll() is None:
            texto = log.read_text(errors="replace")
            if re.search(r"^FIN .*\n", texto, re.M) or "Guru" in texto or "abort()" in texto:
                break
            time.sleep(1)
    finally:
        q.kill()
        q.wait()
        img.unlink()
    texto = log.read_text(errors="replace")
    if not re.search(r"^FIN .*\n", texto, re.M) or "ATASCO" in texto:
        return f"{nombre:15} ERROR: no termino. Ver {log.name}"
    return medir(nombre, c, texto, mic, marcas, thd)


def medir(nombre, c, texto, mic, marcas, thd):
    vad, sal = [], []
    for linea in texto.splitlines():
        p = linea.split()
        if len(p) == 5 and p[0] == "F":
            assert int(p[1]) == len(vad) * BLOQUE, "se perdio un bloque del registro"
            vad.append(int(p[2]))
            sal.append(np.frombuffer(base64.b64decode(p[4]), "<i2"))
    vad, sal = np.array(vad), np.concatenate(sal)
    assert len(sal) == len(mic) // BLOQUE * BLOQUE, "salida incompleta"
    # La deteccion existe cuando termina el bloque que la contiene.
    inicios = (np.where((vad[1:] == 1) & (vad[:-1] == 0))[0] + 2) * BLOQUE
    temprano = int((inicios <= ARRANQUE).sum())
    inicios = inicios[inicios > ARRANQUE]
    lat, usados = [], set()
    utiles = [m for m in marcas if m[0] > ARRANQUE]
    for a, b in utiles:
        h = [int(x) for x in inicios if a < x <= b + FS // 2]
        if h:
            lat.append((h[0] - a) / 16)
            usados |= set(h)

    def db(x):
        return 20 * np.log10(np.sqrt((x[ARRANQUE:].astype(float) ** 2).mean()) / 32768 + 1e-9)
    detecta = (f"{sum(x < 500 for x in lat):2}/{len(utiles)} en <500 ms, {len(lat):2}/{len(utiles)} en total"
               if utiles else f"robot solo, {temprano} en el arranque")
    return (f"{nombre:15} THD {thd * 100:4.1f} % | mic {db(mic):6.1f} salida {db(sal):6.1f} dBFS | "
            f"{detecta:36} | falsas {len(inicios) - len(usados):2} | "
            f"VAD activo {vad[ARRANQUE // BLOQUE:].mean() * 100:3.0f} %")


def main():
    nombres = [a for a in sys.argv[1:] if a != "--lista"] or list(CASOS)
    malos = [n for n in nombres if n not in CASOS]
    if malos:
        sys.exit(f"Casos desconocidos: {', '.join(malos)}. Usa --lista")
    if "--lista" in sys.argv:
        for n in nombres:
            print(n, json.dumps({**BASE, **CASOS[n]}))
        return
    if not ROBOT.exists():
        sys.exit("Falta la voz del robot: ejecuta ../prueba-barge-in/generar_voz.sh")
    if not (BUILD / "simulacion_barge_in.bin").exists():
        sys.exit("Falta compilar: idf.py build")
    qemu = buscar_qemu()
    crear_voces()
    CORRIDAS.mkdir(exist_ok=True)
    with ThreadPoolExecutor(EN_PARALELO) as ex:
        filas = list(ex.map(lambda n: correr(n, {**BASE, **CASOS[n]}, qemu), nombres))
    print("\n".join(filas))
    if any("ERROR" in f for f in filas):
        sys.exit(1)


if __name__ == "__main__":
    main()
