"""Comprueba la coherencia de pinout.csv, netlist-esperado.csv y bom.csv.

Uso: python3 hardware/mainboard-v1/verificacion/verificar_fase2.py
Termina con codigo 1 si encuentra algun error. Solo usa la biblioteca estandar.
"""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "datos"

# ESP32-S3-WROOM-1 Datasheet v1.8, tabla 3-1: pin del modulo -> GPIO.
PIN_A_GPIO = {
    4: 4, 5: 5, 6: 6, 7: 7, 8: 15, 9: 16, 10: 17, 11: 18, 12: 8, 13: 19, 14: 20, 15: 3,
    16: 46, 17: 9, 18: 10, 19: 11, 20: 12, 21: 13, 22: 14, 23: 21, 24: 47, 25: 48, 26: 45,
    27: 0, 28: 35, 29: 36, 30: 37, 31: 38, 32: 39, 33: 40, 34: 41, 35: 42, 36: 44, 37: 43,
    38: 2, 39: 1,
}
PSRAM = {35, 36, 37}  # tabla 3-1, nota b
# Unicas redes admitidas en pines con funcion reservada (tablas 3-1 y 4-1).
RESERVADOS = {
    0: "GPIO0_BOOT", 3: "NC", 45: "NC", 46: "NC",
    19: "USB_DN", 20: "USB_DP", 43: "UART0_TX", 44: "UART0_RX",
}
# Numero de pines que debe tener cada integrado, incluido el pad termico.
PINES_POR_REF = {"U1": 9, "U2": 9, "U3": 3, "U4": 6, "U5": 41, "U6": 17, "U7": 20, "Q1": 8, "J2": 17}


def leer(nombre):
    with open(BASE / nombre, newline="", encoding="utf-8") as archivo:
        return list(csv.DictReader(archivo))


def main():
    errores = []
    pinout, netlist, bom = leer("pinout.csv"), leer("netlist-esperado.csv"), leer("bom.csv")

    # 1. GPIO: sin repetir, completos y con el pin fisico correcto.
    gpios = [int(f["gpio"]) for f in pinout]
    errores += [f"GPIO{g} repetido" for g, n in Counter(gpios).items() if n > 1]
    if set(gpios) != set(PIN_A_GPIO.values()):
        errores.append(f"GPIO faltantes o sobrantes: {set(gpios) ^ set(PIN_A_GPIO.values())}")
    for f in pinout:
        if PIN_A_GPIO.get(int(f["pin_modulo"])) != int(f["gpio"]):
            errores.append(f"GPIO{f['gpio']}: pin de modulo {f['pin_modulo']} incorrecto")

    # 2. Conflictos con PSRAM, USB, UART0 y arranque; senales repetidas.
    for f in pinout:
        gpio, senal = int(f["gpio"]), f["senal"]
        if gpio in PSRAM and senal != "NC":
            errores.append(f"GPIO{gpio} es de la PSRAM y tiene {senal}")
        if gpio in RESERVADOS and senal != RESERVADOS[gpio]:
            errores.append(f"GPIO{gpio} reservado: se esperaba {RESERVADOS[gpio]}, tiene {senal}")
    senales = Counter(f["senal"] for f in pinout if f["senal"] != "NC")
    errores += [f"Senal {s} en {n} GPIO" for s, n in senales.items() if n > 1]

    # 3. Netlist: cada pin una sola vez y ninguna red con un solo pin.
    pines = Counter((f["referencia"], f["pin"]) for f in netlist)
    errores += [f"{r}.{p} aparece {n} veces" for (r, p), n in pines.items() if n > 1]
    redes = defaultdict(list)
    for f in netlist:
        redes[f["red"]].append((f["referencia"], f["pin"]))
    errores += [f"Red {r} con un solo pin: {p}" for r, p in redes.items() if r != "NC" and len(p) < 2]
    for ref, esperado in PINES_POR_REF.items():
        real = sum(1 for r, _ in pines if r == ref)
        if real != esperado:
            errores.append(f"{ref}: {real} pines, se esperaban {esperado}")

    # 4. El pinout y el netlist dicen lo mismo sobre el modulo (U5).
    red_u5 = {f["pin"]: f["red"] for f in netlist if f["referencia"] == "U5"}
    for f in pinout:
        if red_u5.get(f["pin_modulo"]) != f["senal"]:
            errores.append(f"GPIO{f['gpio']}: pinout {f['senal']}, netlist {red_u5.get(f['pin_modulo'])}")

    # 5. El BOM y el netlist tienen las mismas referencias; hay codigo y stock.
    refs_bom = [r for f in bom for r in f["referencia"].split()]
    errores += [f"{r} repetida en el BOM" for r, n in Counter(refs_bom).items() if n > 1]
    diferencia = set(refs_bom) ^ {f["referencia"] for f in netlist}
    if diferencia:
        errores.append(f"Referencias que no coinciden entre BOM y netlist: {sorted(diferencia)}")
    for f in bom:
        if f["referencia"].startswith("TP"):
            continue
        if not f["codigo_lcsc"] or not f["stock"].isdigit() or int(f["stock"]) < 100:
            errores.append(f"{f['referencia']}: sin codigo LCSC o con stock menor que 100")
        if len(f["referencia"].split()) != int(f["cantidad"]):
            errores.append(f"{f['referencia']}: cantidad incorrecta")

    usados = sum(1 for f in pinout if f["senal"] != "NC")
    print(f"{usados} GPIO usados | {len(refs_bom)} referencias | {len(netlist)} pines | {len(redes) - 1} redes")
    for e in errores:
        print("ERROR:", e)
    print("RESULTADO:", f"{len(errores)} errores" if errores else "sin errores")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
