#!/usr/bin/env python3
"""Guía las 8 pruebas de barge-in y guarda audio y resultados en resultados/.

Uso, con el entorno de ESP-IDF activo:
    python prueba.py PUERTO {mic,parlante,eco,retardo,voz,control,falsas,bargein,resumen}
"""
import argparse
import array
import base64
import binascii
import json
import math
import operator
import queue
import random
import statistics
import sys
import threading
import time
import wave
from pathlib import Path

import serial

FS = 16000
CHIRP_N = 1600
RAIZ = Path(__file__).resolve().parent / "resultados"

# Límites de la guía (criterio propio). Cambiarlos ANTES de probar.
RETARDO_MEDICIONES, RETARDO_TOLERANCIA = 10, 1
MARGEN_REF = 32          # la referencia va 2 ms adelante del eco medido
VOZ_N, VOZ_MIN = 20, 20
CONTROL_S, CONTROL_MIN = 60, 5
FALSAS_S, FALSAS_MAX = 300, 1
BARGE_N, BARGE_MIN, BARGE_MS = 20, 18, 500
TRAMO_FALSO_S = 2        # una detección pegada cuenta 1 por cada 2 s
ESPERA_VOZ_S = 4

ORDEN = ["mic", "parlante", "eco", "retardo", "voz", "control", "falsas", "bargein"]
FRASES = ["para", "espera", "oye Michi", "no, otra cosa", "un momento", "cállate", "sí, gracias",
          "eso no", "qué hora es", "cambia de tema"]


class Falla(Exception):
    pass


class Placa:
    """Protocolo de texto del firmware: comando -> 'OK ...' o 'ERR ...'; eventos 'EV ...'."""

    def __init__(self, puerto):
        self.puerto = puerto
        self.resp, self.eventos = queue.Queue(), queue.Queue()
        self.ser = None
        self.conectar()

    def conectar(self, limite=30):
        fin = time.monotonic() + limite
        while time.monotonic() < fin:
            try:
                self._abrir()
                for _ in range(6):
                    try:
                        self.cmd("estado", 1.5)
                        self._vaciar()
                        return
                    except Falla:
                        pass
            except (serial.SerialException, OSError):
                pass
            self.cerrar()
            time.sleep(0.5)
        raise Falla(f"No responde en {self.puerto}. Usa el USB nativo (rotulado USB) y revisa el firmware.")

    def _abrir(self):
        s = serial.Serial()
        s.port, s.baudrate, s.timeout, s.write_timeout = self.puerto, 115200, 0.1, 2
        s.dtr = s.rts = False
        s.open()
        self.ser = s
        threading.Thread(target=self._leer, args=(s,), daemon=True).start()

    def cerrar(self):
        if self.ser:
            self.ser.close()
            self.ser = None

    def _leer(self, s):
        pend = b""
        while True:
            try:
                pend += s.read(max(1, s.in_waiting))
            except (serial.SerialException, OSError, TypeError, AttributeError):
                return
            *lineas, pend = pend.split(b"\n")
            for l in lineas:
                l = l.decode("ascii", "replace").strip()
                if l.startswith("EV vad "):
                    p = l.split()
                    try:
                        self.eventos.put((int(p[2]), int(p[3]), int(p[4]), float(p[5])))
                    except (IndexError, ValueError):
                        pass
                elif l.startswith(("OK ", "ERR ", "D ")):
                    self.resp.put(l)

    def _vaciar(self):
        time.sleep(0.2)
        for q in (self.resp, self.eventos):
            while not q.empty():
                q.get_nowait()

    def _enviar(self, texto):
        try:
            self.ser.write(texto.encode() + b"\n")
        except (serial.SerialException, OSError, AttributeError) as e:
            raise Falla(f"Se perdió la conexión: {e}") from e

    def cmd(self, texto, limite=5):
        self._enviar(texto)
        nombre, fin = texto.split()[0], time.monotonic() + limite
        while (resta := fin - time.monotonic()) > 0:
            try:
                l = self.resp.get(timeout=resta)
            except queue.Empty:
                break
            if l.startswith("ERR"):
                raise Falla(l)
            if l.startswith(f"OK {nombre}"):
                return l.split()[2:]
        raise Falla(f"Sin respuesta a '{texto}'")

    def estado(self):
        return {k: int(v) for k, v in (p.split("=") for p in self.cmd("estado"))}

    def reiniciar(self):
        self.cmd("reset")
        self.cerrar()
        time.sleep(2)
        self.conectar()

    def audio(self, ini, n):
        """Pistas (mic, ref, salida) de un rango ya congelado. Reintenta las líneas dañadas."""
        bloques, pedir = {}, [(ini, n)]
        for _ in range(4):
            for a, m in pedir:
                self._enviar(f"volcar {a} {m}")
                while True:
                    try:
                        l = self.resp.get(timeout=5)
                    except queue.Empty:
                        break
                    if l.startswith("ERR"):
                        raise Falla(l)
                    if l.startswith("OK volcar"):
                        break
                    try:
                        _, p, crc, b64 = l.split()
                        datos = base64.b64decode(b64, validate=True)
                        if binascii.crc32(datos) == int(crc, 16):
                            bloques[int(p)] = datos
                    except (ValueError, binascii.Error):
                        pass
            pedir = [(p, min(256, ini + n - p)) for p in range(ini, ini + n, 256) if p not in bloques]
            if not pedir:
                x = array.array("h", b"".join(bloques[p] for p in sorted(bloques)))
                return x[0::3], x[1::3], x[2::3]
        raise Falla(f"El volcado quedó con {len(pedir)} bloques dañados")

    def grabado(self, ini, fin):
        """Congela, baja [ini, fin) recortado a lo disponible y reanuda."""
        a, b = map(int, self.cmd("congelar"))
        try:
            ini, fin = max(ini, a), min(fin, b)
            if fin <= ini:
                raise Falla("Ese tramo ya no está en la grabación")
            return ini, self.audio(ini, fin - ini)
        finally:
            self.cmd("seguir")


# ---------- Señales ----------

def correlacion(patron, x, lags):
    """Correlación normalizada (-1 a 1) del patrón contra x en cada desplazamiento."""
    ep, n, r = math.sqrt(sum(v * v for v in patron)), len(patron), []
    for L in lags:
        t = x[L:L + n]
        et = math.sqrt(sum(v * v for v in t))
        r.append(sum(map(operator.mul, patron, t)) / (ep * et) if ep and et else 0.0)
    return r


def dbfs(x):
    return 20 * math.log10(max(1e-9, math.sqrt(sum(v * v for v in x) / max(1, len(x))) / 32768))


def inicio_de_voz(x, fin):
    """Muestra donde empieza la voz que termina en `fin`, o None si no se distingue del fondo."""
    N = 160
    e = [dbfs(x[k:k + N]) for k in range(0, min(fin, len(x)) - N + 1, N)]
    if len(e) < 100:
        return None
    piso = statistics.median(e[:len(e) // 2])
    activo = [v > piso + 10 for v in e]
    k = len(e) - 1
    while k >= 0 and not activo[k] and len(e) - k < 40:
        k -= 1
    if k < 0 or not activo[k]:
        return None
    ini = k
    while k >= 0 and ini - k <= 15:   # tolera pausas de 150 ms dentro de la frase
        if activo[k]:
            ini = k
        k -= 1
    return None if ini <= len(e) // 2 else ini * N


def guardar_wav(ruta, pistas):
    with wave.open(str(ruta), "wb") as w:
        w.setnchannels(len(pistas))
        w.setsampwidth(2)
        w.setframerate(FS)
        inter = array.array("h", bytes(2 * len(pistas) * len(pistas[0])))
        for k, p in enumerate(pistas):
            inter[k::len(pistas)] = p
        w.writeframes(inter.tobytes())


# ---------- Sesión ----------

class Sesion:
    def __init__(self, placa, carpeta=RAIZ):
        self.p, self.dir = placa, carpeta
        self.dir.mkdir(parents=True, exist_ok=True)
        self.json = self.dir / "resultados.json"
        self.r = json.loads(self.json.read_text()) if self.json.exists() else {}
        self.conf = self.r.setdefault("config", {"vol": -20, "gan": 2, "retardo": 640, "atraso_afe": 0})

    def guardar(self):
        self.json.write_text(json.dumps(self.r, indent=2, ensure_ascii=False) + "\n")

    def anotar(self, prueba, ok, **datos):
        self.r[prueba] = {"aprobada": ok, "fecha": time.strftime("%Y-%m-%d %H:%M"),
                          "config": dict(self.conf), **datos}
        if ok is False:  # lo que sigue ya no significa nada
            for q in ORDEN[ORDEN.index(prueba) + 1:]:
                self.r.pop(q, None)
        self.guardar()
        print(f"\n{'APROBADA' if ok else 'NO APROBADA'}: {prueba}  {json.dumps(datos, ensure_ascii=False)}")

    def preparar(self, play=0, aec=1, detener=0):
        self.p.cmd("play 0")
        for k in ("vol", "gan", "retardo"):
            self.p.cmd(f"{k} {self.conf[k]}")
        self.p.cmd(f"aec {aec}")
        self.p.cmd(f"detener {detener}")
        self.p.cmd("seguir")
        self.p.cmd(f"play {play}")
        time.sleep(2)            # que el AEC converja
        self.p.cmd("limpiar")
        self.p._vaciar()

    def verificar_sincronia(self):
        """Una muestra perdida separa la referencia del eco: la medición no sirve."""
        e = self.p.estado()
        malos = {k: e[k] for k in ("ovf_tx", "ovf_rx", "descartes", "err_fetch") if e[k]}
        if malos:
            raise Falla(f"Se perdió audio {malos}. Medición anulada: reinicia la placa y repite.")
        return e

    def wav(self, nombre, pistas):
        guardar_wav(self.dir / f"{nombre}.wav", pistas)

    def grabar(self, segundos, nombre):
        time.sleep(segundos + 0.2)
        i = self.p.estado()["i"]
        _, pistas = self.p.grabado(i - segundos * FS, i)
        self.wav(nombre, pistas)
        return pistas

    def esperar_silencio(self, limite=15):
        """Espera a que el VAD lleve 1 s en silencio. Falso si se queda pegado."""
        voz = self.p.estado()["vad"]  # pudo quedar en voz antes de empezar a escuchar eventos
        fin, desde = time.monotonic() + limite, time.monotonic()
        while time.monotonic() < fin:
            try:
                voz = self.p.eventos.get(timeout=0.1)[0]
                desde = time.monotonic()
            except queue.Empty:
                if not voz and time.monotonic() - desde > 1:
                    return True
        return False

    # ----- pruebas -----

    def mic(self):
        self.preparar()
        input("Párate a 1 m. Enter y habla 10 s con voz normal... ")
        self.p.cmd("limpiar")
        pistas = self.grabar(10, "1-mic")
        e = self.verificar_sincronia()
        print(f"Pico {e['pico']} de 32767, {e['sat']} muestras saturadas, nivel {dbfs(pistas[0]):.0f} dBFS")
        ok = preguntar("Escucha resultados/1-mic.wav (canal 1). ¿Se entiende bien?") and e["sat"] == 0
        self.anotar("mic", ok, pico=e["pico"], saturadas=e["sat"], dbfs=round(dbfs(pistas[0]), 1))

    def parlante(self):
        self.preparar(play=1)
        print("Sube el volumen hasta el uso normal del robot. +N / -N en dB, Enter para terminar.")
        while (t := input(f"vol {self.conf['vol']} dB > ").strip()):
            try:
                v = max(-60, min(0, self.conf["vol"] + int(t)))
            except ValueError:
                continue
            self.p.cmd(f"vol {v}")
            self.conf["vol"] = v
        ok = preguntar("¿Suena sin distorsión y a un volumen de uso real?")
        self.p.cmd("play 0")
        self.anotar("parlante", ok, sonometro_1m=input("Lectura del sonómetro a 1 m (opcional): ").strip())

    def eco(self):
        while True:
            self.preparar(play=1)
            print("Guarda silencio 20 s...")
            pistas = self.grabar(20, "3-eco")
            e = self.verificar_sincronia()
            self.p.cmd("play 0")
            print(f"Pico {e['pico']} de 32767, {e['sat']} saturadas, ganancia {6 * self.conf['gan']} dB")
            if e["sat"] == 0 or self.conf["gan"] == 0:
                break
            self.conf["gan"] -= 1
            print("Satura: bajo la ganancia digital del micrófono 6 dB y repito.")
        eco, sal = dbfs(pistas[0]), dbfs(pistas[2])
        self.anotar("eco", e["sat"] == 0, pico=e["pico"], saturadas=e["sat"], gan=self.conf["gan"],
                    eco_dbfs=round(eco, 1), salida_aec_dbfs=round(sal, 1))
        print("Si cambió la ganancia, los niveles de la prueba 1 bajaron lo mismo; no hace falta repetirla.")

    def medir_retardo(self):
        time.sleep(0.2)          # la grabación reanuda 20 ms después de "seguir"
        t = int(self.p.cmd("chirp")[0])
        time.sleep(0.6)
        d = self.conf["retardo"]
        ini, (mic, ref, _) = self.p.grabado(t, t + 8000)
        if ini != t:
            raise Falla("El chirp quedó fuera de la grabación")
        patron = ref[d:d + CHIRP_N]
        c = correlacion(patron, mic, range(0, 8000 - CHIRP_N))
        k = max(range(len(c)), key=lambda q: abs(c[q]))
        return k, abs(c[k])

    def retardo(self):
        print("Silencio en el cuarto. Suenan 10 chirridos, con 2 reinicios en medio.")
        medidas = []
        for n in range(RETARDO_MEDICIONES):
            if n in (4, 7):
                print("  reinicio...")
                self.p.reiniciar()
            if n in (0, 4, 7):
                self.preparar()
            k, calidad = self.medir_retardo()
            self.verificar_sincronia()
            print(f"  {n + 1}: {k} muestras ({k / 16:.2f} ms), correlación {calidad:.2f}")
            medidas.append((k, calidad))
        ks = [k for k, _ in medidas]
        med = int(statistics.median(ks))
        nitido = min(q for _, q in medidas) >= 0.3
        ok = nitido and all(abs(k - med) <= RETARDO_TOLERANCIA for k in ks)
        if ok:
            self.conf["retardo"] = max(0, med - MARGEN_REF)
        self.anotar("retardo", ok, medidas=ks, mediana=med, correlacion_min=round(min(q for _, q in medidas), 2))
        if not nitido:
            print("Correlación baja: sube el volumen o revisa el cableado del parlante y del micrófono.")

    def turno(self, n, total):
        """Avisa en un momento al azar y espera la detección. Devuelve (evento o None, falsas, aviso)."""
        falsas = 0
        fin = time.monotonic() + random.uniform(3, 8)
        print(f"[{n}/{total}] espera...", end="", flush=True)
        while (resta := fin - time.monotonic()) > 0:
            try:
                voz, *_ = self.p.eventos.get(timeout=resta)
            except queue.Empty:
                break
            if voz:
                falsas += 1
                if falsas >= 3:
                    return None, falsas, None
                print(" (falsa detección)", end="", flush=True)
                if self.p.estado()["detener"]:
                    self.p.cmd("play 1")
                if not self.esperar_silencio():
                    return None, falsas, None
                fin = time.monotonic() + random.uniform(3, 8)
        aviso = self.p.estado()["i"]
        print(f"  >>> DI: «{random.choice(FRASES)}»", end="", flush=True)
        limite = time.monotonic() + ESPERA_VOZ_S
        while (resta := limite - time.monotonic()) > 0:
            try:
                ev = self.p.eventos.get(timeout=resta)
            except queue.Empty:
                break
            if ev[0]:
                return ev, falsas, aviso
        return None, falsas, aviso

    def ronda(self, total, prefijo, play):
        """`total` turnos de habla. Devuelve la lista de resultados."""
        filas = []
        for n in range(1, total + 1):
            if play:
                self.p.cmd("play 1")
                time.sleep(1.5)
            if not self.esperar_silencio():
                print(f"[{n}/{total}] el VAD se quedó pegado en voz")
                filas.append({"detectada": False, "falsas": 1, "latencia_ms": None, "pegado": True})
                self.p.cmd("play 0")
                self.esperar_silencio()
                continue
            ev, falsas, aviso = self.turno(n, total)
            fila = {"detectada": ev is not None, "falsas": falsas, "latencia_ms": None}
            time.sleep(1)
            if ev:
                _, ahora, out, _ = ev
                ini, pistas = self.p.grabado(out - 3 * FS, out + FS // 2)
                self.wav(f"{prefijo}-{n:02d}", pistas)
                k = inicio_de_voz(pistas[2], out - ini)
                if k is not None:
                    onset = ini + k - self.conf["atraso_afe"]
                    fila["latencia_ms"] = round((ahora - onset) / 16)
                print(f"  detectada, latencia estimada {fila['latencia_ms']} ms")
                self.esperar_silencio()
            elif aviso is not None:
                _, pistas = self.p.grabado(aviso, aviso + ESPERA_VOZ_S * FS)
                self.wav(f"{prefijo}-{n:02d}-NO", pistas)
                print("  NO detectada")
            else:
                print("  sin turno: demasiadas detecciones falsas")
            filas.append(fila)
        self.verificar_sincronia()
        return filas

    def medir_atraso_afe(self, prefijo):
        """Atraso entre micrófono y salida del AFE, por correlación en las frases sin eco."""
        v = []
        for ruta in sorted(self.dir.glob(f"{prefijo}-[0-9][0-9].wav"))[:5]:
            with wave.open(str(ruta)) as w:
                x = array.array("h", w.readframes(w.getnframes()))
            mic, sal = x[0::3], x[2::3]
            a = max(0, 3 * FS - 8000)
            c = correlacion(mic[a:a + 6000], sal[a:], range(0, min(3000, len(sal) - a - 6000)))
            if c and max(map(abs, c)) > 0.5:
                v.append(max(range(len(c)), key=lambda q: abs(c[q])))
        return int(statistics.median(v)) if v else None

    def voz(self):
        for f in self.dir.glob("5-voz-*.wav"):
            f.unlink()
        self.preparar()
        input("Párate a 1 m, parlante en silencio. Di cada frase cuando aparezca. Enter... ")
        filas = self.ronda(VOZ_N, "5-voz", play=False)
        si = sum(f["detectada"] for f in filas)
        atraso = self.medir_atraso_afe("5-voz")
        self.conf["atraso_afe"] = atraso or 0
        self.anotar("voz", si >= VOZ_MIN, detectadas=si, total=VOZ_N, falsas=sum(f["falsas"] for f in filas),
                    atraso_afe=atraso)
        if atraso is None:
            print("No pude medir el atraso del AFE: las latencias de la prueba 8 saldrán algo menores que las reales.")

    def contar_falsas(self, segundos, prefijo):
        """Detecciones con el usuario callado. Un VAD pegado cuenta una vez por cada TRAMO_FALSO_S."""
        e = self.p.estado()
        # Un VAD que ya venía en voz no emite evento: contarlo desde el inicio.
        fin, desde, tramos = e["i"] + segundos * FS, e["i"] if e["vad"] else None, []
        t0 = time.monotonic()
        while (resta := segundos - (time.monotonic() - t0)) > 0:
            print(f"\r  faltan {resta:4.0f} s, detecciones: {len(tramos) + (desde is not None)} ", end="", flush=True)
            try:
                voz, ahora, out, _ = self.p.eventos.get(timeout=min(1, resta))
            except queue.Empty:
                continue
            if voz:
                desde = ahora
                if len(tramos) < 10:
                    time.sleep(0.6)
                    _, pistas = self.p.grabado(out - 2 * FS, out + FS // 2)
                    self.wav(f"{prefijo}-{len(tramos) + 1:02d}", pistas)
            elif desde is not None:
                tramos.append((desde, ahora))
                desde = None
        if desde is not None:
            tramos.append((desde, fin))
        print()
        self.verificar_sincronia()
        dur = [max(0, b - a) / FS for a, b in tramos]
        return sum(max(1, math.ceil(d / TRAMO_FALSO_S)) for d in dur), round(sum(dur), 1)

    def control(self):
        input(f"Prueba SIN cancelación de eco. Cállate {CONTROL_S} s. Enter... ")
        self.preparar(play=1, aec=0)
        n, s = self.contar_falsas(CONTROL_S, "6-control")
        self.p.cmd("play 0")
        self.p.cmd("aec 1")
        self.anotar("control", n >= CONTROL_MIN, falsas=n, segundos_en_voz=s)
        if n < CONTROL_MIN:
            print("El eco casi no dispara el VAD: el volumen es muy bajo y la prueba 7 no exigiría nada.")

    def falsas(self):
        input(f"Con cancelación de eco. Cállate {FALSAS_S // 60} min. Enter... ")
        self.preparar(play=1)
        n, s = self.contar_falsas(FALSAS_S, "7-falsas")
        self.p.cmd("play 0")
        self.anotar("falsas", n <= FALSAS_MAX, falsas=n, segundos_en_voz=s)

    def bargein(self):
        for f in self.dir.glob("8-bargein-*.wav"):
            f.unlink()
        input("Párate a 1 m. El robot habla; interrúmpelo cuando aparezca la frase. Enter... ")
        self.preparar(play=1, detener=1)
        filas = self.ronda(BARGE_N, "8-bargein", play=True)
        self.p.cmd("play 0")
        self.p.cmd("detener 0")
        lat = [f["latencia_ms"] for f in filas if f["latencia_ms"] is not None]
        si = sum(f["detectada"] for f in filas)
        lentas = sum(v >= BARGE_MS for v in lat)
        sin = si - len(lat)
        self.anotar("bargein", si - lentas - sin >= BARGE_MIN, detectadas=si, total=BARGE_N,
                    a_tiempo=si - lentas - sin, sin_latencia=sin, falsas=sum(f["falsas"] for f in filas),
                    latencia_mediana_ms=statistics.median(lat) if lat else None,
                    latencia_max_ms=max(lat, default=None))
        print("La latencia es una estimación a partir de la salida del AEC.")
        if sin:
            print(f"{sin} detecciones sin latencia medible no cuentan como aprobadas: "
                  "escucha sus WAV (canal 3) y decide.")


def preguntar(t):
    while (r := input(f"{t} [s/n] ").strip().lower()) not in ("s", "n"):
        pass
    return r == "s"


def resumen(r):
    print("Config:", r.get("config"))
    for q in ORDEN:
        d = dict(r.get(q, {}))
        ok = d.pop("aprobada", None)
        d.pop("config", None)
        print(f"{ORDEN.index(q) + 1}. {q:9} {'pendiente' if ok is None else 'APROBADA' if ok else 'NO APROBADA'}  {d or ''}")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("puerto", help="por ejemplo /dev/cu.usbmodem1101")
    a.add_argument("prueba", choices=ORDEN + ["resumen"])
    a.add_argument("--forzar", action="store_true", help="correr aunque la prueba anterior no esté aprobada")
    o = a.parse_args()
    if o.prueba == "resumen":
        f = RAIZ / "resultados.json"
        resumen(json.loads(f.read_text()) if f.exists() else {})
        return
    try:
        s = Sesion(Placa(o.puerto))
        faltan = [q for q in ORDEN[:ORDEN.index(o.prueba)] if not s.r.get(q, {}).get("aprobada")]
        if faltan and not o.forzar:
            raise Falla(f"Antes debes aprobar: {', '.join(faltan)} (o usa --forzar)")
        try:
            getattr(s, o.prueba)()
        finally:
            try:
                s.p.cmd("play 0")
            except Falla:
                pass
    except Falla as e:
        sys.exit(f"\nERROR: {e}")
    except KeyboardInterrupt:
        sys.exit("\nCancelada; no se guardó resultado.")


if __name__ == "__main__":
    main()
