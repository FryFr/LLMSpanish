# Criterios de layout: mainboard v1

Reglas para diseñar la PCB, antes de mover una sola pieza. Estado: **propuesta, pendiente de aprobación**. El layout no ha empezado y sigue bloqueado por la prueba de barge-in.

Cada regla indica de dónde sale:

- **[Dn]**: datasheet de la tabla de fuentes de `decisiones.md`. **[Ln]**: fuente nueva, al final de este archivo.
- **Cálculo**: sale de una fórmula citada, con datos del proyecto.
- **Criterio propio**: decisión razonable sin un documento que la exija. Un ingeniero puede cambiarla.
- **NO VERIFICADO**: falta comprobarlo antes de fabricar.

## 1. Qué falta decidir o medir

| Dato | Bloquea |
|---|---|
| Resultado de la prueba de barge-in | Todo el layout: puede cambiar el bloque de audio |
| Cuerpo del robot: medidas interiores y altura disponible | La placa final, no la v1 |
| Servos elegidos, con corriente de bloqueo y orden de pines | Etapa 3 |
| Footprints de J1 y J2 comparados con sus planos | Etapa 1 |

**Decidido:** 90 × 65 mm como máximo, antena incluida. Rectangular, con cuatro agujeros M3 (criterio propio).

### El producto: un gato de escritorio

La referencia es un asistente con forma de gato: cabeza redonda con pantalla circular por cara, orejas, brazos que se mueven, cuerpo que se angosta hacia el cuello y base redonda. Todavía no hay un diseño formal del cuerpo.

**La v1 no pretende caber en ese cuerpo.** Sirve para validar el circuito en la mesa o en una base de prueba. Un cuerpo de ese estilo probablemente pedirá una placa más pequeña, redonda o dividida en dos. Por eso la v1 se orienta como si ya estuviera adentro, y así la distribución se reutiliza:

| Zona de la placa, en vertical (65 de ancho × 90 de alto) | Qué va | En el gato |
|---|---|---|
| Borde superior | Pantalla (J6) y micrófono (J5) | Cables cortos hacia la cabeza |
| Esquina superior | ESP32, con la antena por fuera | Arriba, lejos de la fuente y los servos |
| Un costado | Servos (J7 a J12) y C7 | Brazos, cabeza y giro del cuerpo |
| Costado opuesto | Audio (U6) y parlante (J4), hacia abajo | Parlante en el cuerpo, lejos del micrófono |
| Borde inferior | 5 V (J1) y USB-C (J2) | Cables por detrás de la base, sin verse |

- 90 mm de alto incluyen los 6 mm de antena: la placa en sí mide 84 mm.
- El micrófono va en la cabeza y el parlante en el cuerpo. Falta probar cuánto ruido mecánico de los servos llega al micrófono.
- **Botones:** solo de desarrollo en la v1. En el producto, RESET y BOOT quedan ocultos.
- **Altura:** las piezas más altas son la bornera, C7 y los pines de conexión. En la versión final conviene cambiarlos por conectores bajos.
- **Decidido:** la v1 lleva pantalla (GC9A01 redonda, por J6) y no lleva cámara. Agregar una cámara después exigiría replantear los pines: solo quedan libres los GPIO 1, 2, 41 y 42.

Esta asignación es criterio propio. Las etapas 1 y 2 la ponen a prueba.

## 2. Capas

Placa de 4 capas, 1,6 mm, apilado JLC04161H-7628: cobre exterior de 35 µm (1 oz), interior de 15,2 µm (0,5 oz) y 0,2104 mm entre L1 y L2 [L3].

| Capa | Uso | Fuente |
|---|---|---|
| L1, arriba | Componentes, señales y potencia | [L1], Four-Layer PCB Design |
| L2 | GND completo. **Ninguna pista** | [L1] |
| L3 | 3,3 V, relleno de GND y pocas señales | [L1] |
| L4, abajo | Pocas señales y GND. Sin componentes | [L1] |

- **La potencia de 5 V va en L1, no en L3.** El cobre interior es más delgado y disipa peor: para 6 A necesitaría unos 18 mm de ancho, contra 3,5 mm afuera (cálculo, sección 3).
- **GND no se parte en zonas.** La corriente de los servos se separa de la lógica por ubicación: servos, C7 y entrada de 5 V quedan juntos, para que su retorno no cruce la zona del ESP32 ni la de audio (criterio propio). Así se cumple el "retorno separado" de `decisiones.md`.

## 3. Ancho de pistas

### Potencia

Fórmula de IPC-2221: `I = k × ΔT^0,44 × A^0,725`, con k = 0,048 afuera y 0,024 adentro [L4]. Se usa ΔT = 10 °C. La fórmula es conservadora y no se consultó la norma original, solo fuentes que la reproducen.

TI pide que la ruta de potencia del eFuse soporte **al menos el doble** de la corriente máxima [D7, 11.1]. Se usa la segunda columna:

| Red | Corriente máxima | Ancho mínimo a esa corriente | Ancho mínimo al doble | Regla |
|---|---|---|---|---|
| 5V_IN y 5V_PROT | 4,56 A | 2,4 mm | 6,3 mm | Zona de cobre, 6,5 mm o más |
| 5V_SERVO | 2,98 A | 1,4 mm | 3,5 mm | Zona de cobre, 3,6 mm o más |
| 5V_SYS | 1,58 A | 0,6 mm | 1,5 mm | 1,5 mm o más |
| 5V_LDO y VBUS | 1 A (supuesto, con margen) | 0,3 mm | — | 0,8 mm o más (criterio propio) |
| 3V3, tramo principal | 0,4 A | 0,1 mm | — | 0,65 mm o más: Espressif pide 25 mil [L1] |
| 3V3, ramas | — | — | — | 0,25 mm o más: 10 mil [L1] |
| SPK_P y SPK_N | 0,9 A de pico (1,6 W a 4 Ω) | 0,3 mm | — | 0,8 mm o más, cortas y parejas. Maxim pide pistas anchas y de baja resistencia [D4, Layout and Grounding] |

- Donde el pad es más angosto que la regla, la pista se ensancha apenas sale de él.
- **Vías de potencia:** 1 vía de 0,3 mm por cada 0,5 A, y nunca menos de 2. Una vía de 0,3 mm con 18 µm de metalizado [L2] soporta unos 0,7 A con k interior (cálculo). El mínimo de 2 es de Espressif [L1].

### Señales

| Regla | Valor | Límite de JLCPCB [L2] | Fuente |
|---|---|---|---|
| Ancho de señal | 0,2 mm | 0,09 mm | Criterio propio |
| Separación | 0,2 mm; 0,15 mm solo entre pads finos | 0,09 mm | Criterio propio |
| Vía normal | Agujero 0,3 mm, diámetro 0,7 mm | 0,15 / 0,25 mm | Anillo de 0,2 mm, recomendado por JLCPCB |
| Cobre al borde de la placa | 0,5 mm | 0,2 mm | Criterio propio |
| Texto de serigrafía | 1,0 mm de alto, trazo de 0,15 mm | Los mismos valores | [L2] |

Los footprints de U1 y U2 traen vías térmicas de 0,2 / 0,5 mm. Su anillo es de 0,15 mm: el mínimo absoluto de JLCPCB, no el recomendado. Decidir en la etapa 2 si se cambian.

## 4. Reglas por bloque

### ESP32-S3 y antena

- Módulo **en una esquina**, con los 6 mm de la antena **por fuera** de la placa. Es la ubicación que Espressif recomienda con más fuerza [L1, General Principles of PCB Layout for Modules].
- El punto de alimentación de la antena queda del lado de la esquina, a 2 mm o menos del borde lateral [L1, figura Keepout Zone].
- Si la antena no puede salir, se recorta la placa debajo de ella y hasta 15 mm hacia el lado interior [L1, misma figura].
- En el robot, 15 mm libres de la carcasa en todas las direcciones [L1].
- Lejos de la antena: J2 (USB), J3 (UART) y sus puntos de prueba [L1].
- C12 y C13 junto al pin de 3,3 V del módulo. Vías de GND junto a cada capacitor [L1].
- R17 pegada al módulo. Pistas de UART cortas y rodeadas de GND [L1].

### USB

- Orden: J2 → U4 → R11 y R12 → U5. U4 lo más cerca posible del conector, con conexiones muy cortas a D+, D-, VBUS y GND [D9, 2.2 y 2.3].
- R11 y R12 del lado del módulo [L1].
- Par diferencial de 90 Ω ± 10 %, de igual longitud, con GND continuo debajo y sin vías si es posible. Si hay vías, un par de vías de GND al lado [L1].
- Punto de partida: pistas de 0,25 mm separadas 0,15 mm (~92 Ω, fórmula aproximada). **NO VERIFICADO**: confirmar con la calculadora de JLCPCB. El riesgo es bajo, porque el USB de este chip es Full-Speed [D2, 4.2.1.7].

### Alimentación

- El camino J1 → Q1 → U1 y U2 es corto y directo. Capacitores, R4, R7, C3, C6 y divisor de EN pegados a sus pines, con retorno corto al GND del chip y lejos de señales que conmutan [D7, 11.1].
- D1 pegado a la entrada. D2 y D3 pegados a las salidas de U1 y U2 [D7, 11.1].
- C9 y C10 pegados a U3 [D23, 6.2].
- C7 junto a los conectores de los servos (criterio propio).

### Audio

- U6 cerca de J4 y lejos de U2, U7 y los conectores de servos (criterio propio).
- C16 y C17 pegados a VDD de U6 [D4, Power-Supply Input].
- GND alrededor de las señales de audio [D4, Layout and Grounding].
- J5 (micrófono) en el borde superior y J4 (parlante) abajo. Espressif pide alejar el micrófono del parlante [D5]; el conector solo facilita los cables.

### Servos y display

- C21 pegado a VCC de U7. GND alrededor. Sin esquinas de 90° en señales [D26, 7.1 y 7.2].
- R20 pegada al módulo, que es donde nace SCK (criterio propio).

**Para revisar en el esquemático:** el ejemplo de TI pone resistencias de 33 Ω junto a las salidas del 74AHCT541 [D26, 7.2.2]. Nuestro diseño no las tiene, y los cables de servo son largos. Agregarlas costaría seis resistencias. No se ha cambiado nada.

## 5. Calor

Aumento sobre el ambiente = potencia × RθJA. Es una estimación: RθJA depende del cobre real.

| Pieza | Potencia | RθJA | Aumento | Regla |
|---|---|---|---|---|
| U3 (LDO) | 0,48 W en pico; 0,18 W de promedio supuesto | 120 °C/W [D23] | ~58 °C; ~22 °C | La pestaña es **3,3 V, no GND**: zona de 3,3 V de 1 cm² o más en L1, con vías a L3 (criterio propio) |
| U2 (servos) | 2,98² × 47 mΩ = 0,42 W | 65,6 °C/W [D7, 7.4] | ~27 °C | Pad a GND con vías a L2 |
| U1 (lógica) | 1,58² × 47 mΩ = 0,12 W | 65,6 °C/W | ~8 °C | Igual que U2 |
| Q1 | 0,31 W | 50 °C/W con 1 in² de cobre; 125 °C/W con el mínimo [D20] | ~16 a 39 °C | Zona amplia en el drenador |
| U6 (audio) | ~0,28 W a 1,6 W, con 85 % supuesto | 48 °C/W [D4] | ~14 °C | Pad a GND con 4 vías de 0,3 mm. El footprint no las trae |

- Los 47 mΩ son el máximo de RON hasta 85 °C de temperatura de unión [D7].
- U3 se aleja del módulo ESP32, que admite hasta 65 °C de ambiente [D1].
- Vías dentro de un pad: sin relleno pueden robar soldadura. Decidir en la etapa 2 si se pide el relleno de JLCPCB, que tiene costo adicional (NO VERIFICADO).

## 6. Mecánica y uso

Todo criterio propio:

- Conectores en los bordes. Botones accesibles, con RESET y BOOT separados.
- Nombre de cada conector, polaridad y pin 1 visibles en la serigrafía.
- Pin 1 y orden **señal, V+, GND** marcados en cada servo.
- Puntos de prueba accesibles con el robot conectado, y uno de GND cerca de cada grupo.
- 1 mm libre alrededor de la cabeza de cada tornillo.

## 7. Etapas y qué vas a ver

Cada etapa termina con una pausa y tu visto bueno.

| # | Etapa | Entregable | Tu decisión |
|---|---|---|---|
| 1 | Contorno, agujeros y conectores | Imagen 2D y 3D | ¿Los cables salen por donde tendría sentido en el gato? |
| 2 | Ubicación de todas las piezas | 2D, 3D y conexiones pendientes | ¿Botones, LED y puntos de prueba en buen lugar? |
| 3 | Potencia y GND | Una imagen por capa | Revisión contra la sección 3 |
| 4 | USB, audio y demás señales | Una imagen por capa | Revisión contra la sección 4 |
| 5 | DRC y lista para el ingeniero | Reporte completo | ¿Pasa a revisión humana? |

Las imágenes quedarán en `salidas/`. También puedes abrir la placa en KiCad: Alt+3 muestra la vista 3D, y Archivo > Revertir recarga los cambios.

**Mover un conector es fácil en las etapas 1 y 2, y costoso después de la 3.**

## 8. Verificación

- [ ] DRC sin errores, con las reglas de la sección 3 cargadas. Ningún aviso se silencia: cada uno se explica.
- [ ] Cero conexiones pendientes, y placa igual al esquemático.
- [ ] L2 revisada a mano: sin pistas ni cortes largos.
- [ ] Anchos de potencia medidos en su punto más angosto.
- [ ] Distancia de cada capacitor a su pin revisada contra la sección 4.
- [ ] Límites de JLCPCB consultados de nuevo antes de pedir.
- [ ] Revisión de un ingeniero.

**Pasar el DRC no significa que el diseño sea bueno.** El DRC mide separaciones y conexiones; no sabe si un capacitor está lejos ni si el audio va a zumbar.

## Fuentes nuevas

Consultadas el 2026-12-23.

| ID | Documento | Enlace |
|---|---|---|
| L1 | Espressif, ESP32-S3 Hardware Design Guidelines, PCB Layout Design | [docs.espressif.com](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/pcb-layout-design.html) |
| L2 | JLCPCB, PCB Manufacturing & Assembly Capabilities | [jlcpcb.com](https://jlcpcb.com/capabilities/pcb-capabilities) |
| L3 | JLCPCB, Controlled Impedance PCB Parameters and Stackup | [jlcpcb.com](https://jlcpcb.com/impedance) |
| L4 | Altium, IPC-2221 Calculator (fuente secundaria), y Qorvo, PCB Trace Power Handling Calculator | [altium.com](https://resources.altium.com/p/ipc-2221-calculator-pcb-trace-current-and-heating), [qorvo.com](https://qorvo.com/design-hub/design-tools/pcb-trace-power-handling-calculator) |
