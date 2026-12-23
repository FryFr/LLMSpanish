#!/usr/bin/env python3
"""Compara, pin por pin, el netlist exportado por KiCad con netlist-esperado.csv.

Uso: python3 verificacion/comparar_netlist.py netlist.xml [--parcial]

netlist.xml se obtiene con: kicad-cli sch export netlist --format kicadxml
--parcial omite las referencias que aun no estan dibujadas (solo para trabajar por bloques).

Tambien compara valor y footprint con bom.csv. No comprueba que el circuito sea correcto.
"""
import csv
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

DATOS = Path(__file__).resolve().parent.parent / "datos"


def leer_kicad(ruta):
    raiz = ET.parse(ruta).getroot()
    comps = {c.get("ref"): (c.findtext("value", ""), c.findtext("footprint", ""))
             for c in raiz.iter("comp")}
    pines = {}
    for red in raiz.iter("net"):
        nombre = red.get("name").removeprefix("/")
        for nodo in red.iter("node"):
            pines[(nodo.get("ref"), nodo.get("pin"))] = nombre
    return comps, pines


def main():
    parcial = "--parcial" in sys.argv
    comps, real = leer_kicad(next(a for a in sys.argv[1:] if not a.startswith("--")))
    with open(DATOS / "netlist-esperado.csv", newline="") as f:
        esperado = {(r["referencia"], r["pin"]): r["red"] for r in csv.DictReader(f)}
    with open(DATOS / "bom.csv", newline="") as f:
        bom = {ref: (r["valor"], r["footprint_kicad"])
               for r in csv.DictReader(f) for ref in r["referencia"].split()}

    dif = []
    refs_esp = {ref for ref, _ in esperado}
    faltan = refs_esp - set(comps)
    if not parcial:
        dif += [f"falta el componente {r}" for r in sorted(faltan)]
    dif += [f"componente no esperado {r}" for r in sorted(set(comps) - refs_esp)]

    comparados = 0
    for (ref, pin), red in sorted(esperado.items()):
        if ref in faltan:
            continue
        comparados += 1
        r = real.get((ref, pin))
        if red == "NC":
            if r is not None and not r.startswith("unconnected-"):
                dif.append(f"{ref}.{pin}: debia quedar sin conexion y esta en {r}")
        elif r != red:
            dif.append(f"{ref}.{pin}: esperado {red}, en KiCad {r}")
    for (ref, pin), r in sorted(real.items()):
        if ref in refs_esp and (ref, pin) not in esperado:
            dif.append(f"{ref}.{pin}: pin no previsto en el CSV, en KiCad {r}")
    for ref, (valor, fp) in sorted(comps.items()):
        v, p = bom.get(ref, (None, None))
        if valor != v:
            dif.append(f"{ref}: valor {valor!r}, en bom.csv {v!r}")
        if fp != p:
            dif.append(f"{ref}: footprint {fp!r}, en bom.csv {p!r}")

    redes = {n for n in real.values() if not n.startswith("unconnected-")}
    print(f"{len(comps)} componentes | {comparados} pines comparados | {len(redes)} redes en KiCad")
    for d in dif:
        print("DIFERENCIA:", d)
    print(f"RESULTADO: {len(dif)} diferencias")
    return 1 if dif else 0


if __name__ == "__main__":
    sys.exit(main())
