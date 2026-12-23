# Prueba de barge-in en protoboard

**Pregunta que responde:** ¿el robot detecta tu voz mientras habla, usando como referencia de eco una copia digital de lo que envía al amplificador?

Si la respuesta es no, el bloque de audio de la placa cambia (opción B de `../docs/decisiones.md`, sección 4). Por eso va antes del layout. Las citas `[Dn]` remiten a esa misma tabla de fuentes.

Estado: **guía y firmware listos; nada se ha probado en una placa real.** El firmware compila y `prueba.py` se verificó contra una placa simulada.

## Material

Dónde comprarlo, con precios: `lista-compras.md`.

| Cantidad | Pieza | Nota |
|---|---|---|
| 1 | ESP32-S3-DevKitC-1 **con PSRAM** (N8R8 o N16R8) | Las versiones sin "R" no tienen PSRAM. El AFE en modo FD con un micrófono usa unos 936 KB de PSRAM y 48 % de un núcleo [D5] |
| 1 | Módulo de micrófono INMP441 | |
| 1 | Módulo MAX98357A | |
| 1 | Parlante de 4 Ω, 3 W o más, **en su caja** | El que irá en el robot. Otro parlante invalida el resultado |
| 1 | Resistencia de 2 kΩ y una de 100 kΩ | Las mismas R18 y R21 de la placa |
| 1 | Capacitor de 10 µF y dos de 100 nF | Junto a los módulos |
| 1 | Protoboard, cables cortos y cable USB de datos | I2S con cables de menos de 10 cm |
| 1 | Cinta métrica y una app de sonómetro | La app sirve para repetir el volumen, no como medida exacta |

## Conexiones

Son los mismos GPIO de `../datos/pinout.csv`, para que el firmware sirva después en la placa.

| DevKitC-1 | INMP441 | MAX98357A |
|---|---|---|
| 3V3 | VDD | — |
| 5V | — | VIN |
| GND | GND **y L/R** | GND |
| GPIO4 | SCK | BCLK |
| GPIO5 | WS | LRC |
| GPIO6 | SD, con 100 kΩ a GND | — |
| GPIO7 | — | DIN |
| GPIO15, con 2 kΩ en serie | — | SD |
| — | — | GAIN a VIN (6 dB [D4]) |

- El parlante va entre las dos salidas del MAX98357A. **Ninguna de las dos se conecta a GND**: es una salida en puente.
- 10 µF y 100 nF entre VIN y GND del amplificador; 100 nF entre VDD y GND del micrófono.
- Guíate por las etiquetas del módulo, no por la posición de los pines: cambia entre fabricantes.
- Algunos módulos MAX98357A traen resistencias propias en SD y GAIN (**NO VERIFICADO** para el tuyo). Revisa su esquemático.
- El amplificador puede pedir unos 0,4 A a volumen máximo (1,6 W con 85 % de eficiencia supuesta). Usa un puerto USB que entregue más de 0,5 A, o una fuente de 5 V aparte con GND común. **No unas la fuente externa con el pin 5V mientras el USB esté conectado.**

### Antes de energizar

- [ ] Sin corto entre 5V y GND, ni entre 3V3 y GND (multímetro).
- [ ] VDD del INMP441 va a **3V3, no a 5V**. Su máximo de operación es 3,63 V [D6].
- [ ] L/R del micrófono está en GND.

## Montaje acústico

Imita la geometría del robot, porque es lo que decide el resultado:

- Micrófono a la distancia del parlante que tendrá en el robot. Anótala. Si aún no la sabes, empieza con 8 cm.
- Micrófono apoyado sobre espuma, sin tocar la caja del parlante. Espressif pide alejarlo y aislarlo de vibraciones [D5].
- Parlante apuntando hacia ti, no hacia el micrófono.
- Marca en el piso el punto a 1 m.

## Cargar el firmware

Está en `prueba-barge-in/`. Necesita ESP-IDF 5.5. Conecta el cable al puerto **USB nativo** de la DevKitC-1 (rotulado `USB`, no `UART`).

```bash
cd hardware/mainboard-v1/pruebas/prueba-barge-in
. ~/tools/esp-idf/export.sh
./generar_voz.sh                  # o ./generar_voz.sh tu_voz.wav
idf.py build
eza /dev/cu.usbmodem*             # para ver el puerto
idf.py -p /dev/cu.usbmodemXXXX flash
```

Si `idf.py` dice que `build` pertenece a otra carpeta, ejecuta `idf.py fullclean` una vez.

Si no encuentra la placa: mantén BOOT, pulsa RESET, suelta BOOT y repite. Cierra `idf.py monitor` antes de usar `prueba.py`: el puerto admite un solo programa.

`generar_voz.sh` usa una voz de macOS. El audio no se sube al repositorio. Lo ideal es usar el TTS real del robot.

## Qué hace el firmware

| Parte | Configuración |
|---|---|
| I2S | Un solo puerto, full-duplex, 16 kHz, dos ranuras de 32 bits (BCLK de 1,024 MHz). TX y RX comparten reloj [D17] |
| Referencia | Copia de las muestras **después** del volumen digital, con el retardo medido menos 32 muestras (2 ms), para que llegue antes que el eco. El margen es criterio propio |
| AFE | `afe_config_init("MR", models, AFE_TYPE_FD, AFE_MODE_HIGH_PERF)`: un micrófono más referencia [D5] |
| Detección | `vad_state` de VADNet, a la salida del AEC. `vad_min_speech_ms` inicial de 128 |
| Reproducción | Voz TTS en español guardada en flash, en bucle. Wi-Fi apagado |
| Micrófono | Ganancia digital de 12 dB, ajustable de 0 a 30 dB en pasos de 6 |
| Registro por USB | Hora de cada detección, y grabación de tres pistas: micrófono, referencia y salida del AEC |

Dos modos adicionales: **sin AEC**, para tener un control, y **medir retardo**, que emite un barrido de tonos y busca su llegada en el micrófono.

Si se pierde una sola muestra, la referencia deja de coincidir con el eco. El firmware lo cuenta y `prueba.py` anula esa medición.

Las grabaciones son importantes: si la prueba falla, dicen por qué. No solo que falló.

## Procedimiento

Haz los pasos en orden. Si uno falla, no sigas: el resultado siguiente no significaría nada. El script lo exige.

```bash
python prueba.py /dev/cu.usbmodemXXXX mic       # luego: parlante, eco, retardo, voz, control, falsas, bargein
python prueba.py /dev/cu.usbmodemXXXX resumen
```

Todo queda en `prueba-barge-in/resultados/`: `resultados.json` y los WAV de tres canales (micrófono, referencia, salida del AEC). Son grabaciones de tu voz y no se suben al repositorio.

| # | Prueba | Cómo | Se aprueba si |
|---|---|---|---|
| 1 | Micrófono | Graba 10 s hablando a 1 m | Se entiende, sin saturar |
| 2 | Parlante | Reproduce la voz y sube hasta el volumen normal de uso. **Fija y anota ese volumen** | Sin distorsión audible |
| 3 | Eco sin saturar | Graba el micrófono mientras suena el parlante | El pico queda por debajo del máximo digital |
| 4 | Retardo | Modo de medición, 10 veces, con 2 reinicios en medio | Siempre el mismo valor, ±1 muestra |
| 5 | Voz sin eco | 20 frases a 1 m, con el parlante en silencio | 20 de 20 detectadas |
| 6 | Control sin AEC | El robot habla 1 min, tú callas | **Debe** haber 5 detecciones falsas o más. Si no, el volumen es muy bajo y la prueba no exige nada |
| 7 | Falsas alarmas | Con AEC, el robot habla 5 min, tú callas | 1 detección o menos |
| 8 | **Barge-in** | Con AEC, interrumpes 20 veces a 1 m con voz normal | 18 de 20 o más, cada una en menos de 500 ms |

Dos detalles de cómo cuenta el script:

- En 6 y 7, una detección que se queda pegada cuenta una vez por cada 2 s. Si no, un VAD siempre activo parecería una sola falsa alarma.
- En 8, la latencia es **estimada**: va desde el inicio de tu voz en la salida del AEC, corregido con el atraso medido en la prueba 5, hasta la detección. Si no se puede estimar, ese intento no cuenta como aprobado.

En la prueba 8, usa frases cortas y variadas ("para", "espera", "oye Michi", "no, otra cosa"), en momentos distintos. El script te las va mostrando. Si puedes, repite 7 y 8 con otra persona y a +6 dB.

Los límites numéricos son **criterio propio**, no de Espressif. `../docs/decisiones.md` solo pide que detecte la voz a volumen normal y a 1 m. Ajústalos **antes** de probar, no después de ver los resultados.

## Decisión

| Resultado | Qué hacer |
|---|---|
| Pasa 7 y 8 | Se mantiene la opción A. Seguir con la placa |
| Falla el paso 4 | Problema de firmware, no de la opción A. Corregir y repetir |
| Muchas falsas alarmas (7) | Revisar en orden: retardo, saturación, distorsión del parlante, vibración. Repetir con menos volumen |
| No te detecta (8) | Escuchar la salida del AEC. Si tu voz está ahí, ajustar el VAD con los comandos `umbral` (0,5 a 0,9999) y `energia` (dBFS, -60 por defecto). Se escriben en `idf.py monitor` y se pierden al reiniciar. Si el AEC la borró, probar otra distancia entre micrófono y parlante |
| Sigue fallando tras esos ajustes | Pasar a la opción B: ES8311 + ES7210 |

El INMP441 tiene 61 dBA de SNR y ESP-SR pide 62 dB o más [D5, D6]. Si queda cerca del límite, repite con un micrófono mejor antes de descartar la opción A.

## Resultados

| Dato | Valor |
|---|---|
| Fecha, módulos y parlante | |
| Distancia entre micrófono y parlante | |
| Volumen digital y nivel a 1 m | |
| Retardo medido (muestras) | |
| 5. Voz sin eco | /20 |
| 6. Detecciones falsas sin AEC, 1 min | |
| 7. Detecciones falsas con AEC, 5 min | |
| 8. Interrupciones detectadas | /20 |
| 8. Latencia mediana y máxima | |
| Decisión | |
