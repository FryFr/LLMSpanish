# Estado del trabajo: mainboard v1

Última actualización: 2026-12-23. Rama: `hardware/pcb-v1`, con commits locales y sin push.

| Fase | Estado |
|---|---|
| 1. Decisiones | Aprobada |
| 2. Especificación | Aprobada |
| 3. Herramientas | Aprobada |
| 4. Esquemático | Aprobada |
| 5. Verificación | Terminada. Ver `revision.md`. **La placa no es apta para fabricar** |
| Prueba de barge-in | Guía y firmware listos. **Sin probar en una placa real** |
| Criterios de layout | Escritos en `criterios-layout.md`. **Layout sin empezar**: espera la prueba de barge-in |

## Esquemático actual

- 96 componentes, 309 pines y 65 redes. ERC: 0 errores y 1 advertencia explicada en `revision.md`.
- Último cambio: R28 a R33, de 33 Ω, en serie entre U7 y los conectores de servo J7 a J12.
- Placa v1: 90 × 65 mm como máximo, antena incluida. Con pantalla y sin cámara. El cuerpo aún no está definido; la idea es un asistente de escritorio con forma de gato.

## Herramientas

- KiCad 10.0.9 en `/Applications/KiCad`, con `kicad-cli` en `/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli`.
- KiCAD-MCP-Server v2.10.0 en `~/tools/KiCAD-MCP-Server`, con dependencias en `node_modules/` y `venv/`.
- Registrado en Claude Code como `kicad`, con alcance de usuario. Para quitarlo: `claude mcp remove --scope user kicad`.
- ESP-IDF v5.5.7 en `~/tools/esp-idf`, con sus herramientas en `~/.espressif`. Activar con `. ~/tools/esp-idf/export.sh`.
- No se usó `--apply` ni se modificó Claude Desktop.

## Siguiente paso

Conseguir las piezas, armar la protoboard y correr las 8 pruebas de `prueba-barge-in.md`. El criterio está en `decisiones.md`, sección 4. **No empezar el layout antes de superarla**: si falla, cambia el bloque de audio.

- El firmware (`prueba-barge-in/`) compila con ESP-SR 3.0.0.
- `prueba.py` se verificó solo contra una placa simulada, que no forma parte del repositorio.
- Hace falta una DevKitC-1 con PSRAM octal (N8R8 o N16R8) y el parlante definitivo en su caja.

## Cómo retomar

1. Leer `decisiones.md` (sección "Fase 2"), `pinout.csv`, `netlist-esperado.csv` y `bom.csv`.
2. Ejecutar `python3 hardware/mainboard-v1/verificar_fase2.py`. Debe terminar sin errores.
3. Comprobar con `claude mcp list` que `kicad` esté conectado.
4. Exportar el netlist y compararlo: `kicad-cli sch export netlist --format kicadxml -o net.xml mainboard-v1.kicad_sch` y `python3 comparar_netlist.py net.xml`. Debe dar 0 diferencias.
5. Leer `revision.md`: NO VERIFICADO, riesgos y lista para el ingeniero revisor.
6. Antes del layout, leer `criterios-layout.md`: reglas, fuentes y las 5 etapas con visto bueno.

## Reglas vigentes

- Trabajar solo dentro de `hardware/mainboard-v1/`. No tocar `src/`, `tests/` ni `docs/protocol.md`.
- Pedir permiso antes de instalar o hacer commit. No hacer push: el repositorio es público.
- No inventar símbolos, footprints ni códigos LCSC. No silenciar avisos de ERC.
- Detenerse al final de cada fase.
- Si el servidor MCP falla dos veces, detenerse y explicar la causa.

## Pendientes conocidos

- Revisar a mano el símbolo local del TPS259531 contra su datasheet.
- `mainboard-v1.kicad_prl` es un archivo local de KiCad: no incluirlo en un commit.
- Comparar el footprint de la bornera J1 con el plano del KF301.
- Elegir los servos, medir su corriente de bloqueo y confirmar el orden de pines.
- Medir la señal de los servos con el cable real, para confirmar los 33 Ω de R28 a R33.
- Medir la corriente de arranque con solo USB conectado.
- Conseguir modelos 3D para J1, J2, SW1 a SW3, U1, U2 y U6: la instalación de KiCad no los trae. Solo afecta la vista 3D.
- Revisión de un ingeniero, con la lista de `revision.md`.
