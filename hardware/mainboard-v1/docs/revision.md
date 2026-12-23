# Mainboard v1: revisión del esquemático

Fecha: 2026-12-23. KiCad 10.0.9. Las citas `[Dn]` remiten a las fuentes de `decisiones.md`.

> **Esta placa NO está lista para fabricar.** Es un borrador de esquemático. No tiene layout y falta la revisión de un ingeniero, además de los pendientes de este documento.

## Estado

| Comprobación | Resultado |
|---|---|
| ERC de KiCad, con advertencias | 0 errores, 1 advertencia explicada (`../salidas/erc.rpt`) |
| Netlist de KiCad contra `../datos/netlist-esperado.csv` | 96 componentes, 309 pines, 65 redes, **0 diferencias** |
| Valores y footprints contra `../datos/bom.csv` | 0 diferencias |
| Pines del símbolo contra pads del footprint | Los 22 footprints coinciden, sin pines ni pads sobrantes |
| Los 9 problemas del borrador anterior | Ninguno está presente |
| PDF | `../salidas/mainboard-v1.pdf`, una hoja A2 |

**Límite de estas pruebas:** demuestran que el dibujo coincide con la especificación. No demuestran que la especificación sea correcta. El circuito no se ha simulado ni montado.

### Advertencia de ERC

`pin_to_pin` en U6, pin 17: el símbolo oficial de KiCad declara el pad térmico como "Unspecified" y avisa al unirlo a GND. La unión es intencional: el datasheet indica que el pad no está conectado internamente [D4, Pin Description]. No hay exclusiones ni reglas silenciadas. KiCad ignora cuatro reglas por defecto; se activaron en una copia y no dieron más avisos.

## Los 9 problemas del borrador anterior

Comprobados en el netlist exportado por KiCad, no en el CSV.

| # | Problema | Qué hay en el esquemático | Resultado |
|---|---|---|---|
| 1 | GPIO19/20 son USB; GPIO3 es de arranque | IO19 va solo a R12 (USB_DN) e IO20 solo a R11 (USB_DP). IO3 sin conexión | Resuelto |
| 2 | GPIO35 a 37 los usa la PSRAM octal | Los tres sin conexión | Resuelto |
| 3 | Pines del MAX98357A | DIN en el pin 1, SD_MODE en el 4 con 2 kΩ en serie, GAIN en el 2 a 5V_SYS por R19 (6 dB), LRCLK en el 14, BCLK en el 16 | Resuelto |
| 4 | L/R del INMP441 no puede flotar | J5 pin 6 a GND. SD con pull-down de 100 kΩ (R21) | Resuelto |
| 5 | 5,1 kΩ en CC1 y en CC2 | A5 a R9 y B5 a R10, cada una de 5,1 kΩ a GND. CC1 y CC2 no se unen | Resuelto |
| 6 | El MP1584 no regula 5 V desde 5 V | No hay convertidor buck. 5 V llega directo por los eFuse, y 3,3 V sale de un LDO | Resuelto |
| 7 | Capacitor antirrebote en paralelo | C14 (EN) y C15 (BTN_USER) van de la señal a GND, en paralelo con el pulsador. GPIO0 no lleva capacitor, como pide Espressif [D3] | Resuelto |
| 8 | PCA9685 contra servos I2C | Sin PCA9685. Seis PWM directos con buffer. **No sirve para los servos I2C de ElectronBot** | Resuelto; difiere de `../../../docs/hardware.md` |
| 9 | Servos alimentados desde USB-C | VBUS solo llega a C11, D5, U4 y TP5. 5V_SERVO sale solo de U2 | Resuelto |

## Cambios aplicados tras la revisión

**C9 pasó de 10 µF a 4,7 µF** (CL21A475KAQNNNE, C1779). Con solo el USB conectado, VBUS carga C11 (1 µF) y, a través de D5, C9. Antes sumaban 11 µF y ahora 5,7 µF. El límite habitual de USB 2.0 es de 10 µF (**NO VERIFICADO** en la norma). El LDL1117 necesita al menos 1 µF en la entrada [D23, sec. 6.2].

Los capacitores de la salida del LDO (C10, C12 y otros) se cargan a través del regulador. Falta medir la corriente de arranque desde USB.

**Se agregaron R28 a R33, de 33 Ω** (0603WAF330JT5E, C23140), en serie entre U7 y los conectores de servo J7 a J12. Reducen los rebotes de la señal en cables largos. TI las muestra en su ejemplo de layout, junto a las salidas [D26, 7.2.2]. El valor es el de ese ejemplo: falta medir la señal con el servo y el cable reales. Si no hacen falta, se montan de 0 Ω.

## NO VERIFICADO

| Tema | Qué falta |
|---|---|
| Símbolo de U1 y U2 (TPS259531) | Dibujado a mano desde [D7], sec. 6. Comparar los 9 pines |
| Footprint de J1 | Es de otro fabricante con el mismo paso. Comparar con el plano del KF301 |
| Footprint de J2 | Coinciden los nombres de los pads. No se pudo descargar el plano del fabricante |
| Dimensiones de los demás footprints | Son oficiales de KiCad. No se midieron contra cada datasheet |
| Pines de servo (J7 a J12) | Señal, V+, GND es lo habitual. Depende del modelo |
| Consumo de los servos | No hay servos elegidos |
| Pines del display (J6) | Válidos solo para el módulo Waveshare [D25] |
| Conectores, LED, pulsadores y C7 | Datos del catálogo de JLCPCB, no del datasheet |
| MAX98357A | Se usó la revisión 7 de 2016. Buscar una posterior |
| Stock y precios | Del 2026-12-23. Repetir antes de pedir |

## Riesgos

| Riesgo | Impacto | Qué hacer |
|---|---|---|
| **Barge-in con referencia de eco por software.** No se encontró respaldo oficial de Espressif | Alto: obligaría a cambiar el bloque de audio | Probar en protoboard **antes del layout** |
| Los servos superan 2,98 A | Medio: U2 limita la corriente, cae la tensión y puede cortar por temperatura | Medir la corriente de bloqueo del servo elegido. El firmware debe leer SERVO_FLT |
| Fuente de 5 A con poco margen | Medio: los límites suman 4,56 A, y ~4,9 A con la tolerancia de ±7,5 % [D7] | Usar una fuente que entregue 5 A continuos |
| Margen del TVS de 0,1 V | Medio: D1 recorta a 19,9 V con 30,2 A [D21] y el máximo absoluto de U1 y U2 es 20 V [D7] | Evaluar los transitorios reales de la fuente |
| Calor en el LDO | Medio: ~58 °C de aumento si el pico fuera continuo. El módulo admite hasta 65 °C de ambiente [D1] | Cobre suficiente en el layout. Medir |
| Salidas del amplificador sin filtro | Bajo o medio: emisiones con cables largos | Cable de parlante corto. Revisar [D4], "Filterless Class D Operation" |

## Lista para el ingeniero revisor

### Alimentación
- [ ] U1 y U2: comparar el símbolo con la tabla "Pin Functions" de SLVSE57C.
- [ ] Q1: confirmar orientación (drenador a la entrada, fuente a la carga) y que V_GS soporta la entrada máxima. El límite es ±25 V [D20].
- [ ] D1 y D2 a D5: confirmar polaridad en el símbolo y en el footprint.
- [ ] Al quitar la fuente, C7 (470 µF) queda cargado. Confirmar que U2 lo tolera: OUT no debe superar IN + 0,3 V [D7, 7.1].
- [ ] Con solo USB conectado, evaluar la fuga inversa de D4 hacia 5V_SYS. Con solo la fuente externa, la de D5 hacia VBUS.
- [ ] Medir la corriente de arranque con solo USB conectado (C9, C11 y los capacitores de 3,3 V).
- [ ] Revisar C3, C6, R4, R7 y el divisor R2/R3 con las ecuaciones de [D7].

### ESP32-S3 y USB
- [ ] Comparar los 41 pines de U5 con la tabla 3-1 de [D1].
- [ ] GPIO3, 45 y 46 quedan sin conexión: confirmar que los valores de arranque por defecto sirven.
- [ ] USB: D+ y D- no están cruzados, y U4 queda junto al conector en el layout.
- [ ] Decidir si el blindaje de J2 va directo a GND.

### Audio, display y servos
- [ ] SD_MODE a 3,3 V con 2 kΩ en serie selecciona el canal izquierdo [D4, tabla 5].
- [ ] Con U6 y U7 sin energía, sus entradas pueden recibir 3,3 V del ESP32-S3. Los límites son 6 V para DIN, BCLK y LRCLK [D4] y 7 V para U7 [D26].
- [ ] Comparar J5 y J6 con los módulos reales antes de conectarlos.
- [ ] Confirmar el orden de pines y los niveles del servo elegido.

### Antes de pasar al layout
- [ ] Prueba de barge-in superada.
- [ ] Servos elegidos y medidos.
- [ ] Footprints de J1 y J2 comparados con sus planos.
- [ ] Stock repetido.

## Cómo repetir las comprobaciones

Desde `hardware/mainboard-v1/`:

```bash
kicad-cli sch erc --severity-all -o salidas/erc.rpt mainboard-v1.kicad_sch
kicad-cli sch export netlist --format kicadxml -o net.xml mainboard-v1.kicad_sch
python3 verificacion/comparar_netlist.py net.xml
```

Si el ERC muestra avisos de librerías no incluidas, abre KiCad una vez y acepta las librerías predeterminadas.
