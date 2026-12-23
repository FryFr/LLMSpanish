# Simulación de la prueba de barge-in

Corre el cancelador de eco y el detector de voz de ESP-SR 3.0.0 en un ESP32-S3 emulado (QEMU), con la misma configuración del firmware de `../prueba-barge-in/`. Sirve para anticipar problemas sin tener las piezas.

**No reemplaza la prueba física.** La voz, la sala, el eco y la distorsión son sintéticos. No simula I2S, vibraciones, el parlante real ni la carga del procesador. El layout sigue esperando `../prueba-barge-in.md`.

## Resultados (2026-12-23)

Salida completa en `resultados.txt`. Micrófono a 8 cm del parlante, robot y usuario a 60 dB SPL a 1 m, salvo donde se indica. No se cuentan los primeros 12 s de cada corrida: el cancelador se está adaptando.

| Caso | Detecta en menos de 500 ms | Falsas alarmas (robot solo, 88 s) |
|---|---|---|
| Robot callado | 22/22 | — |
| Eco sin distorsión, dos semillas | 20/23 y 16/22 | 0 y 0 |
| Robot a 70 dB | 15/23 | — |
| Micrófono a 20 cm | 16/23 | — |
| Distorsión de 1 % | 21/23 | 0 |
| Distorsión de 5 % | 21/23 | 1 |
| Distorsión de 8 % | 13/23 | 12 |
| Distorsión de 14 % | 3/23 | 7, con el detector activo el 87 % del tiempo |
| Referencia sin adelanto | 21/23 | — |
| Referencia 2 ms tarde | 1/23 | — |

Lectura:

- La opción A es posible, pero justa: el criterio es 18/20 y el eco limpio dio 87 % y 73 %.
- La distorsión del parlante y su caja es crítica: empieza a fallar entre 5 % y 8 %.
- La referencia nunca debe llegar después del eco. El firmware la adelanta 32 muestras (2 ms).
- Al arrancar hay una falsa alarma en casi todos los casos con eco. Conviene ignorar el detector en los primeros segundos.

Son muestras pequeñas (22 o 23 frases): una diferencia de dos o tres frases no significa nada.

## Cómo repetirla

Requiere macOS (usa `say` y `afconvert`), ESP-IDF 5.5 y QEMU:

```bash
brew install libslirp
. ~/tools/esp-idf/export.sh     # con el .venv del proyecto desactivado
python $IDF_PATH/tools/idf_tools.py install qemu-xtensa
../prueba-barge-in/generar_voz.sh
idf.py build
```

Después, con el Python del proyecto, que tiene `numpy`:

```bash
uv run python simular.py              # todos los casos, unos 4 minutos
uv run python simular.py eco60 thd8   # solo esos
uv run python simular.py --lista
```

## Detalles del emulador

- QEMU 9.2.2 no ejecuta `recip0.s` ni `rsqrt0.s`. `main/emula.c` las calcula cuando fallan. Una autoprueba al arrancar mide su error (`AUTOPRUEBA` en `corridas/*.log`): menor que 0,0005 %. La placa real usa una estimación menos exacta, que el código refina.
- El USB va desactivado en `sdkconfig.defaults`. Si no, QEMU se queda esperando la calibración del PLL.
- La latencia va desde el inicio de la frase hasta el bloque del AFE que la detecta. No incluye el atraso del I2S ni de las colas.
- La distorsión se calcula con un seno de 100 Hz a nivel máximo y un modelo simple (`tanh`), no con un parlante medido.
