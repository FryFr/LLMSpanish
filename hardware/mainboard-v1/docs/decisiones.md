# Mainboard v1: decisiones

Estado: **Fases 1 a 4 aprobadas el 2026-12-23. Resultado de la verificación en `revision.md`**. Fecha de consulta de fuentes y stock: 2026-12-23.

Convenciones:

- `[Dn]` remite a la tabla de fuentes al final.
- **NO VERIFICADO**: no se pudo confirmar en un documento del fabricante.
- **Inferencia**: conclusión de diseño propia; ningún documento la afirma tal cual.

## Resumen

| # | Tema | Recomendación | Estado |
|---|------|---------------|--------|
| 1 | Servos | Seis servos RC comunes de 5 V, con PWM directo del ESP32-S3 y **sin PCA9685**. Todavía no hay servos comprados | Aprobado |
| 2 | Alimentación | Fuente externa de 5 V / 5 A, rama de servos con eFuse y rama de lógica separada. USB-C solo para datos y lógica | Aprobado |
| 3 | Módulo | ESP32-S3-WROOM-1-**N16R8** (25 GPIO sin restricciones) | Aprobado |
| 4 | Audio | 1 micrófono + referencia digital por software, con TX y RX en el mismo puerto I2S. **Validar en protoboard antes de fabricar** | Aprobado |
| 5 | Forma | Rectangular, con puntos de prueba | Aprobado |
| 6 | Display y micrófono | Ambos como módulo con conector | Aprobado |

## 1. Servos

### Lo que cambia la decisión

Los servos de ElectronBot **no son un producto que se compre hecho**. Son servos RC a los que se les reemplaza la electrónica por la placa `ServoDrive` (STM32F042 + driver FM116B) [D10]. Por lo tanto, "usar los de ElectronBot" implica fabricar y programar seis placas adicionales, salvo que ya existan.

### Opciones

| | A. ElectronBot por I2C | B. PWM con PCA9685 | C. PWM directo del ESP32-S3 |
|---|---|---|---|
| Pines del ESP32-S3 | 2 | 2 (3 con OE) | 6 |
| Componentes en la placa | Pull-ups y conectores | PCA9685 y conectores | Conectores (y quizá adaptador de nivel) |
| Lectura del ángulo real | Sí | No | No |
| Riesgo principal | Servos hechos a mano | Un chip más sin necesidad clara | Compatibilidad de 3,3 V con la entrada del servo. Resuelto en la Fase 2 con un buffer a 5 V |

### Datos comprobados

- El firmware original usa I2C a 100 kHz [D11].
- Los servos usan los identificadores 2, 4, 6, 8, 10 y 12 como dirección de 8 bits [D11], es decir, 0x01 a 0x06 en 7 bits. Ese rango está reservado en la especificación I2C (NXP UM10204, NO VERIFICADO en esta fase). **Necesitan un bus I2C propio**, sin otros dispositivos.
- El maestro original reintenta sin límite si un servo no responde [D11]. El firmware nuevo debe tener tiempo máximo de espera.
- La placa del servo recibe 5 V y genera sus 3,3 V con un LP2992 [D12]. No se identificaron pull-ups I2C en ella: la mainboard debe incluirlos, a 3,3 V.
- El ESP32-S3 tiene un controlador LED PWM de hasta 8 canales y dos MCPWM [D2]. Seis servos caben sin PCA9685, y hay GPIO suficientes (ver sección 3).
- PCA9685PW,118 existe en JLCPCB (C2678753, stock 2764).

### Recomendación

- **Si los servos ElectronBot ya están modificados y funcionan: opción A.** Es lo que indica `../../../docs/hardware.md` y conserva la lectura del ángulo.
- **Si son servos RC comunes, o todavía no hay servos: opción C.** El PCA9685 resuelve una falta de pines que esta placa no tiene.

**Decisión: opción C.** No hay servos disponibles y todo queda sujeto a disponibilidad.

No se recomienda poner ambas interfaces "por si acaso": duplica lo que hay que verificar.

## 2. Alimentación

### Fuente

| Opción | A favor | En contra |
|---|---|---|
| **Fuente externa de 5 V** | Simple, medible, sin baterías | El robot queda con cable |
| LiPo 1S | Portátil | Exige cargador, protección y elevador. Entregar 5 V / 4 A desde 3,5 V con 90 % de eficiencia requiere unos 6,3 A de la celda |

**Recomendación: fuente externa de 5 V.** Es un robot de escritorio. La LiPo agrega el bloque de mayor riesgo de la placa sin ayudar a validar voz, display ni servos.

### Topología propuesta

```
5V_IN ─ protección contra inversión ─┬─ eFuse (EN desde GPIO) ─ 5V_SERVO ─ servos
                                     ├─ 5V_AUDIO ─ MAX98357A
                                     └─ diodo ─┐
USB-C VBUS ─────────────────────────── diodo ─┴─ LDO ─ 3V3 ─ ESP32-S3, display, micrófono
```

- El USB **nunca** alimenta los servos ni el amplificador. Solo permite programar y depurar.
- La habilitación del eFuse lleva pull-down: los servos quedan sin energía hasta que el firmware lo decida.
- Los servos y la lógica comparten GND, con retorno de corriente separado hasta la entrada (tema de layout).

### Presupuesto de corriente

| Consumidor | Típico | Pico | Fuente |
|---|---|---|---|
| ESP32-S3, desde 5 V con LDO | 0,10 A (Wi-Fi en RX) | 0,355 A (Wi-Fi en TX) | [D1] tabla 6-4. El pico no incluye los demás consumos del 3,3 V |
| Display y retroiluminación | 0,05 A | 0,05 A | NO VERIFICADO, depende del módulo |
| Micrófono | < 0,005 A | < 0,005 A | [D6] |
| MAX98357A, 4 Ω a 5 V | < 0,1 A | ~0,75 A | Pico calculado con 3,2 W [D4] y 85 % de eficiencia supuesta |
| **Subtotal sin servos** | **~0,25 A** | **~1,2 A** | |
| 6 servos ElectronBot | NO VERIFICADO | 4,8 A teórico (6 × 0,8 A) | Límite absoluto del FM116B [D13]. El máximo continuo es 0,55 A cada uno: 3,3 A |
| 6 servos RC comunes | NO VERIFICADO | NO VERIFICADO | Depende del modelo |

Los **5 V / 3 A** de `../../../docs/hardware.md` no cubren el peor caso teórico. Se propone limitar la rama de servos a unos 3 A y usar una **fuente de 5 V / 5 A**. El límite se ajustará al medir los servos reales.

### Componentes candidatos

| Función | Candidato | LCSC | Stock | Motivo |
|---|---|---|---|---|
| eFuse de servos | TPS259531DSGR | C2155674 | 2953 | Límite ajustable de 0,5 a 4 A, recorte a 5,7 V, reintento automático [D7] |
| LDO de 3,3 V | TLV75733PDYDR | C22399950 | 15003 | 1 A, encapsulado con pad térmico [D8]. **Reemplazado en la Fase 2** |
| ESD de USB | USBLC6-2SC6 | C7519 | 38594 | Protege D+, D- y VBUS [D9] |

- **Cuidado:** el TPS259521, de nombre casi igual y más stock, recorta a **3,8 V** [D7]. No sirve para 5 V.
- Espressif pide que la fuente de 3,3 V entregue al menos 0,5 A [D1, tabla 6-2] [D3].
- Un LDO basta: en el pico de Wi-Fi disipa (5 − 3,3) × 0,355 ≈ 0,6 W, y es transitorio. Con 92,5 °C/W (JEDEC, encapsulado DYD) serían unos 56 °C de aumento si fuera continuo [D8]. Se prefiere a un buck porque evita ruido de conmutación cerca del micrófono.
- La protección contra inversión y el conector se eligen en la Fase 2.
- El FM116B recomienda 5,0 V como máximo de operación, con 5,5 V de máximo absoluto [D13]. La fuente no debe ajustarse por encima de 5,0 V si se usan servos ElectronBot.

## 3. Módulo ESP32-S3

| Opción | Flash / PSRAM | LCSC | Stock | Comentario |
|---|---|---|---|---|
| **WROOM-1-N16R8** | 16 MB / 8 MB octal | C2913202 | 15642 | Espacio para OTA y modelos de voz |
| WROOM-1-N8R8 | 8 MB / 8 MB octal | C2913201 | 8957 | Unos USD 0,34 menos |
| WROOM-1-N16R16VA | 16 MB / 16 MB octal | no consultado | no consultado | GPIO47 y GPIO48 pasan a 1,8 V [D1, tabla 3-1, nota c] |
| WROOM-2-N16R8V / N32R8V | — | — | — | Descontinuados (EOL) según su datasheet |

**Recomendación: ESP32-S3-WROOM-1-N16R8**, con antena en PCB. La diferencia de precio con el N8R8 es mínima.

Límite que hay que respetar: los módulos R8 operan hasta **65 °C** de temperatura ambiente [D1, tabla 1-1].

### GPIO [D1, tablas 3-1 y 4-1]

| GPIO | Estado |
|---|---|
| 35, 36, 37 | **Prohibidos**: conectados a la PSRAM octal |
| 19, 20 | Reservados: USB D- y D+ |
| 43, 44 | Reservados: UART0 TX y RX, para depurar |
| 0, 3, 45, 46 | Arranque: evitarlos. GPIO0 solo para el botón BOOT |
| **1, 2, 4 a 18, 21, 38 a 42, 47, 48** | **Disponibles: 25** |

- GPIO39 a 42 son también JTAG por pines. Se pueden usar, porque se depura por USB.
- Varios GPIO tienen pulsos bajos de unos 60 µs al encender [D2, tabla 2-2]. Se tendrá en cuenta al asignar señales de servo y habilitación.

Demanda máxima estimada: I2S 4, SD_MODE 1, display 6, servos 6, eFuse 1, botón 1, LED 1. **Total 20 de 25.** (En la Fase 2 se sumó SERVO_FLT: 21.)

## 4. Audio y barge-in

### Qué exige la documentación

- El AEC de ESP-SR **siempre necesita una referencia** de lo que se reproduce. Acepta el formato `MR`: un micrófono más referencia [D5, Audio Front-end].
- Para conversación full-duplex, Espressif recomienda el modo FD, que admite de 1 a 4 micrófonos [D5, AEC]. **Un micrófono es una configuración soportada.**
- La referencia debe tomarse lo más cerca posible del parlante, después del DAC y antes del amplificador [D5, Microphone Design Guidelines].
- El parlante debe distorsionar menos de 3 % por encima de 350 Hz a volumen máximo [D5]. El MAX98357A da 2,5 W con THD+N de 1 % y 3,2 W con 10 %, a 4 Ω y 5 V [D4]. Hay que limitar el volumen por firmware y no usar la potencia máxima.
- El micrófono debe tener **SNR ≥ 62 dB**; se recomiendan más de 64 dB [D5].

### Micrófono

| Modelo | SNR | JLCPCB | Situación |
|---|---|---|---|
| INMP441 | **61 dBA** [D6] | C5438445, **stock 0** | No llega al mínimo de ESP-SR por 1 dB. El catálogo de TDK lo marca NR/ND (dato visto en buscador) |
| ICS-43434 | 65 dBA ([DS-000069 v1.2](https://cdn.sparkfun.com/assets/a/9/c/9/1/DS-000069-ICS-43434-v1.2.pdf)) | C5656610, stock 4164 | **Descontinuado**: DigiKey indica última compra el 2026-06-15 (dato visto en buscador) |
| ZTS6672 | 64 dBA [D14] | C55317711, stock 4897 | I2S, activo en catálogo. Datasheet obtenido de un distribuidor |

El INMP441 se consigue en módulos y sirve para el prototipo, pero **no es una base sólida para el producto**. El ZTS6672 es el candidato para una versión posterior.

### Referencia de eco

| | A. Digital, por software | B. Por hardware, con códec |
|---|---|---|
| Circuito | Micrófono I2S + MAX98357A | ES8311 + ES7210 + NS4150B + micrófono analógico |
| Origen de la referencia | Copia de las muestras enviadas al amplificador | Salida del DAC capturada por un canal del ADC |
| Respaldo de Espressif | No se encontró documentación oficial que lo valide | Es la opción **predeterminada y recomendada** en Korvo-2 V3.1 [D15]. EchoEar V1.2 usa los mismos chips [D16] |
| Complejidad | 2 circuitos integrados | 3 circuitos integrados, I2C, MCLK y parte analógica |
| Stock en JLCPCB | MAX98357AETE+T C910544: 15891 | ES7210 C365743: 39899. ES8311 C962342: 91335. NS4150B C189961: 232037 |

**Por qué A puede funcionar (inferencia):** el punto que recomienda Espressif está antes del amplificador, así que tampoco captura su distorsión. En contenido, equivale a las muestras digitales. Lo que A no garantiza por sí sola es la **sincronía**. Se resuelve con el micrófono y el amplificador en el **mismo puerto I2S en full-duplex**, donde TX y RX comparten BCLK y WS [D17]. Así el retardo es constante y se calibra una vez.

Compatibilidad a 16 kHz con 64 ciclos por trama, BCLK de 1,024 MHz: INMP441 acepta de 0,5 a 3,2 MHz [D6], ZTS6672 de 0,768 a 4,8 MHz [D14], y MAX98357A acepta de 8 a 96 kHz [D4].

### Recomendación

**Opción A, con una condición: probar el barge-in en protoboard antes de fabricar.** Bastan un ESP32-S3-DevKitC-1, un módulo INMP441 y uno MAX98357A con el parlante final.

- Si el robot detecta voz mientras habla, a volumen normal y a 1 m, se mantiene A.
- Si no, se pasa a B, que es más compleja pero sigue el diseño de Espressif.

Es el **mayor riesgo técnico de la placa** y se puede resolver sin gastar en PCB. El esquemático puede avanzar en paralelo.

## 5. Forma

| Opción | A favor | En contra |
|---|---|---|
| **Rectangular con puntos de prueba** | Fácil de medir, corregir y conectar | No entra en el cuerpo final |
| Circular de ~85 mm | Cercana al producto | Fija la mecánica antes de validar la electrónica |

**Recomendación: rectangular.** La v1 debe responder si el circuito funciona. El esquemático se reutiliza en la versión circular. Se dejarán puntos de prueba en cada alimentación, I2S, SPI, señales de servo, EN y GPIO0.

## 6. Display y micrófono

**Recomendación: ambos como módulo con conector.**

- **Display:** el GC9A01 es el controlador integrado en el panel. En JLCPCB no hay stock del componente. Además, debe ir en la cara del robot. Lógica de 1,65 a 3,3 V y analógica de 2,5 a 3,3 V [D18]: se alimenta con 3,3 V.
- **Micrófono:** Espressif pide alejarlo del parlante y aislarlo de vibraciones [D5], algo difícil si está soldado a la placa. Con conector se puede cambiar el INMP441 por otro micrófono I2S sin rehacer la mainboard. L/R irá conectado a GND (canal izquierdo) y SD llevará pull-down de 100 kΩ [D6].

El orden de pines cambia entre fabricantes de módulos. Se confirmará con el módulo real antes de cerrar la Fase 2.

## Fase 2: especificación

Archivos: `../datos/pinout.csv`, `../datos/netlist-esperado.csv` y `../datos/bom.csv`. `python3 ../verificacion/verificar_fase2.py` comprueba que sean coherentes entre sí. **No comprueba que el circuito sea correcto**: eso exige revisión humana.

### Resultado

- 96 referencias, 309 pines y 65 redes, sin errores de coherencia.
- 26 GPIO usados: 21 de funciones, 2 de USB, 2 de UART0 y el de BOOT. **Quedan libres 1, 2, 41 y 42.**
- Ningún GPIO repetido ni en conflicto con USB, PSRAM, flash o arranque.

### Cambios respecto a la Fase 1

| Cambio | Motivo |
|---|---|
| LDO: LDL1117S33R en lugar de TLV75733PDYDR | El encapsulado DYD no tiene footprint en KiCad 10. El LDL1117 usa SOT-223 y soporta hasta 18 V de entrada [D23] |
| Dos eFuse TPS259531 en lugar de uno | El segundo protege la lógica y el audio. Un adaptador equivocado de hasta 18 V no llega al ESP32 [D7] |
| Buffer SN74AHCT541 para las señales de servo | Acepta como alto desde 2 V y entrega niveles de 5 V [D26]. El ESP32-S3 garantiza 2,64 V [D1, tabla 6-3] |
| SERVO_FLT a GPIO18 | Permite que el firmware detecte una sobrecarga o un atasco |
| Ganancia del amplificador en 6 dB | Ver "Audio" |

### Valores calculados

| Parámetro | Cálculo | Resultado |
|---|---|---|
| Límite de la rama de servos | R7 = 680 Ω: 2000 / 680 + 0,04 [D7, ec. 4] | 2,98 A |
| Límite de lógica y audio | R4 = 1,3 kΩ | 1,58 A |
| Suma de límites | | 4,56 A: la fuente de 5 A alcanza |
| Carga de C7 (470 µF) | C6 = 22 nF: 42000 / 22000 = 1,9 V/ms [D7, ec. 2 y 3] | ~0,9 A |
| Arranque de la lógica | Divisor 100 kΩ / 47 kΩ, umbral de 1,2 V [D7, 7.5] | 3,75 V. Con 18 V de entrada, EN queda en 5,75 V (máximo recomendado: 6 V) |
| Pérdida en Q1 | 4,56² × 14,8 mΩ [D20] | 0,31 W |
| Disipación del LDO | (4,5 − 3,3) × 0,4 A, a 120 °C/W [D23] | 0,48 W y ~58 °C de aumento **si el pico fuera continuo**. Con 0,15 A de promedio supuesto: ~22 °C |

### Decisiones de circuito

- **Alimentación:** Q1 evita daños por inversión de polaridad. D1 es un TVS de **12 V**, no de 5 V: uno de 5 V conduciría sin parar, hasta quemarse, si alguien conecta 12 V.
- **USB:** solo alimenta el LDO, a través de D5. Con USB solo, la placa se programa, pero no hay audio ni servos.
- **Audio:** con GAIN a VDD la ganancia es de 6 dB. La salida a plena escala es de 2,1 + 6 = 8,1 dBV, es decir, 2,54 Vrms o 1,6 W a 4 Ω [D4]. El amplificador no llega a recortar con 5 V, y esa baja distorsión favorece el AEC. Si falta volumen, retirar R19 da 9 dB.
- **AMP_SD_MODE:** lleva 2 kΩ en serie, porque el amplificador puede quedar sin energía con el ESP32 encendido [D4]. El pull-down interno lo mantiene apagado al arrancar.
- **BOOT sin capacitor:** Espressif lo desaconseja, porque el chip podría entrar en modo descarga [D3]. El antirrebote se hace por firmware. RESET y el botón de usuario sí llevan capacitor en paralelo.
- **Display:** el orden de pines es el del módulo Waveshare de 1,28" [D25]. **Otros módulos GC9A01 usan otro orden.** Ese módulo consume 31,2 mA a 3,3 V según su fabricante.
- **SCK del display:** lleva 33 Ω en serie, pero no el capacitor a GND que sugiere Espressif. El módulo tiene un convertidor de nivel TXB0108 y no conviene cargar esa línea (inferencia).

### Qué comprar para el prototipo

- Módulo **Waveshare 1.28inch LCD Module** (GC9A01).
- Módulo de micrófono **INMP441**. Se conecta por cables, según las etiquetas del módulo.
- ESP32-S3-DevKitC-1 y módulo MAX98357A, para la prueba de barge-in.
- Seis servos RC de **5 V** con cable de tres hilos. Conviene elegirlos con corriente de bloqueo publicada: seis bloqueados a la vez superarían los 3 A y el eFuse cortaría.

### NO VERIFICADO

- **Símbolo del TPS259531:** no existe en KiCad 10. Se dibujó uno local (`../michibot.kicad_sym`) a partir de [D7], sección 6. Requiere revisión humana pin por pin.
- **Bornera J1:** se usa un footprint de otro fabricante con el mismo paso de 5 mm. Falta comparar los planos.
- **Conector J2:** los pines siguen el estándar USB-C [D24]. No se pudo descargar el plano del fabricante; el footprint oficial de KiCad es específico para este modelo.
- **Orden de los pines de servo** (señal, V+, GND): es el habitual, pero depende del modelo.
- **Conectores, LED, pulsadores y C7:** datos tomados del catálogo de JLCPCB, no del datasheet.
- **Barge-in con referencia por software:** sigue pendiente la prueba en protoboard.

## Fase 4: esquemático

Archivo: `../mainboard-v1.kicad_sch`, una hoja A2 con seis bloques. `../verificacion/comparar_netlist.py` compara el netlist de KiCad con `../datos/netlist-esperado.csv` y `../datos/bom.csv`.

### Símbolos elegidos al dibujar

| Ref. | Símbolo | Motivo |
|---|---|---|
| D1 | `Device:D_Zener` | `Device:D_TVS` representa un TVS bidireccional y el SMBJ12A es unidireccional |
| Q1 | `Transistor_FET:FDS9435A` | No hay símbolo del FDS6679AZ. Mismo tipo y mismos pines: 1-3 fuente, 4 puerta, 5-8 drenador [D20] |
| U1, U2 | `michibot:TPS259531DSG` | Símbolo local |
| U3 | `Regulator_Linear:LD1117S33TR_SOT223` | No hay símbolo del LDL1117. Mismos pines [D23] |

### Cambio posterior a la verificación

C9 pasó de 10 µF a 4,7 µF para que VBUS cargue 5,7 µF en lugar de 11 µF. Detalle en `revision.md`.

### Avisos de ERC

Resultado con KiCad 10.0.9: **0 errores y 1 advertencia**. No hay exclusiones ni reglas silenciadas. Las cuatro reglas que KiCad ignora por defecto se activaron en una copia y no agregaron avisos.

| Aviso | Explicación |
|---|---|
| `pin_to_pin` en U6, pin 17 (PAD) | El símbolo oficial de KiCad declara ese pad como "Unspecified", y KiCad avisa al unirlo a GND. La conexión a GND es la prevista [D4] |

`PWR_FLAG` en 5V_PROT, 5V_LDO, VBUS y GND: esas redes reciben energía a través de conectores, Q1 o diodos, que KiCad no reconoce como fuentes.

Para que el ERC no muestre avisos de "library not included", KiCad necesita su tabla global de librerías. Se crea al abrir el programa por primera vez y aceptar la configuración predeterminada.

## Anexo: los 9 problemas del borrador anterior

| # | Problema | Resultado | Evidencia |
|---|---|---|---|
| 1 | GPIO19/20 son USB; GPIO3 es de arranque | **Confirmado** | [D1] tablas 3-1 y 4-1. GPIO3 no tiene pull interno |
| 2 | GPIO35 a 37 con PSRAM octal | **Confirmado** | [D1] tabla 3-1, nota b |
| 3 | MAX98357A: datos, ganancia y encapsulado | **Confirmado** | [D4]. DIN es el pin 1 y SD_MODE el pin 4 (TQFN). Ganancia: 15 dB con 100 kΩ a GND, 12 dB a GND, 9 dB sin conectar, 6 dB a VDD, 3 dB con 100 kΩ a VDD. Encapsulados: TQFN-16 de 3 × 3 mm o WLP-9 |
| 4 | L/R del INMP441 no puede flotar | **Confirmado** | [D6]. Es una entrada lógica que elige el canal; solo se definen los niveles alto y bajo |
| 5 | 5,1 kΩ en CC1 y en CC2 | **Confirmado** | [D24]: el dispositivo debe exponer Rd en CC1 y en CC2, con valor de 5,1 kΩ |
| 6 | MP1584 no regula 5 V desde 5 V | **Confirmado por principio** | Un buck solo reduce tensión y siempre tiene caída. La cifra exacta está NO VERIFICADA: no se pudo descargar el datasheet |
| 7 | Capacitor antirrebote en paralelo | **Confirmado por principio** | En serie bloquea la corriente continua y el pin no lee un nivel estable. Es teoría de circuitos, no un dato de datasheet |
| 8 | PCA9685 contra servos I2C | **Confirmado** | Contradice `../../../docs/hardware.md`. Ver sección 1 |
| 9 | Servos desde USB-C | **Confirmado** | Pico teórico de 4,8 A [D13] contra 3 A de USB-C sin PD [D19] |

El pinout anterior tenía además UART RX en GPIO20, que es USB D+, y SCK en GPIO3.

## Fuentes

| ID | Documento | Origen |
|---|---|---|
| D1 | Espressif, ESP32-S3-WROOM-1 & WROOM-1U Datasheet v1.8 | [espressif.com](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf) |
| D2 | Espressif, ESP32-S3 Series Datasheet | [espressif.com](https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf) |
| D3 | Espressif, ESP32-S3 Hardware Design Guidelines, Schematic Checklist | [docs.espressif.com](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) |
| D4 | Maxim, MAX98357A/MAX98357B, 19-6779 Rev 7 (2/16): Electrical Characteristics, Pin Description | [copia en Adafruit](https://cdn-shop.adafruit.com/product-files/3006/MAX98357A-MAX98357B.pdf). Comprobar si Analog Devices tiene una revisión posterior |
| D5 | Espressif, ESP-SR User Guide (rama master) | [docs.espressif.com](https://docs.espressif.com/projects/esp-sr/en/latest/esp-sr-en-master.pdf) |
| D6 | InvenSense, INMP441 Datasheet Rev 1.1 (05/21/2014): tablas 1 a 3, Pin Configurations | [copia en CERN](https://microcontroller-course.web.cern.ch/Project_Material/resources/INMP441.pdf) |
| D7 | TI, TPS2595xx, SLVSE57C: sección 5, Device Comparison Table | [ti.com](https://www.ti.com/lit/ds/symlink/tps2595.pdf) |
| D8 | TI, TLV757P: sección 5.4 y Electrical Characteristics | [ti.com](https://www.ti.com/lit/ds/symlink/tlv757p.pdf) |
| D9 | ST, USBLC6-2 | [st.com](https://www.st.com/resource/en/datasheet/usblc6-2.pdf) |
| D10 | ElectronBot, README | [github.com](https://github.com/peng-zhihui/ElectronBot) |
| D11 | ElectronBot, firmware: `ElectronBot-fw/Bsp/robot.cpp`, `robot.h`, `Core/Src/i2c.c` | Mismo repositorio, `2.Firmware/` |
| D12 | ElectronBot, esquemático `ServoDrive/Main.SchDoc`. Se leyeron componentes y nombres de red, no la conectividad completa | Mismo repositorio, `1.Hardware/` |
| D13 | FM116B, datasheet (2019-09-26) | Mismo repositorio, `5.Docs/Datasheets/` |
| D14 | ZillTek, ZTS6672, DS-4.0 | [copia en Huaqiu](https://file1.huaqiu.com/web3/M00/68/E6/wKgZO2pHZBqANrdIABUdNNBKuHI702.pdf) |
| D15 | Espressif, ESP32-S3-Korvo-2 V3.1 User Guide, AEC Path | [docs.espressif.com](https://docs.espressif.com/projects/esp-adf/en/release-v2.x/design-guide/dev-boards/user-guide-esp32-s3-korvo-2.html) |
| D16 | Espressif, esquemático EchoEar V1.2 | [dl.espressif.com](https://dl.espressif.com/AE/esp-dev-kits/EchoEar_SCH_V1_2.pdf) |
| D17 | Espressif, ESP-IDF, I2S (ESP32-S3), Full-duplex | [docs.espressif.com](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/peripherals/i2s.html) |
| D18 | GalaxyCore, GC9A01A Rev 1.0 Preliminary (2019-07-02) | [copia en Waveshare](https://files.waveshare.com/upload/5/5e/GC9A01A.pdf) |
| D19 | TI, SLYY109B, USB Type-C | [ti.com](https://www.ti.com/lit/wp/slyy109b/slyy109b.pdf) |
| D20 | onsemi, FDS6679AZ | [onsemi.com](https://www.onsemi.com/pdf/datasheet/fds6679az-d.pdf) |
| D21 | Vishay, SMBJ5.0A a SMBJ188A | [vishay.com](https://www.vishay.com/docs/88392/smbj.pdf) |
| D22 | Vishay, SS12 a SS16 | [vishay.com](https://www.vishay.com/docs/88746/ss12.pdf) |
| D23 | ST, LDL1117, DS12022 Rev 7 | [st.com](https://www.st.com/resource/en/datasheet/ldl1117.pdf) |
| D24 | ST, AN5225, USB Type-C: tabla 2 y sección de pines CC | [st.com](https://www.st.com/resource/en/application_note/an5225-introduction-to-usb-typec-power-delivery-for-stm32-mcus-and-mpus-stmicroelectronics.pdf) |
| D25 | Waveshare, 1.28inch LCD Module, esquemático y wiki | [waveshare.com](https://files.waveshare.com/upload/b/b4/1.28inch_LCD_Module_SchDoc.pdf) |
| D26 | TI, SN74AHCT541, SCLS269Q | [ti.com](https://www.ti.com/lit/ds/symlink/sn74ahct541.pdf) |
| — | Símbolos y footprints | Librerías oficiales de KiCad, etiqueta 10.0.0. Se comprobó que existen, no sus dimensiones |
| — | Stock y códigos LCSC | Catálogo de JLCPCB, consultado el 2026-12-23. El stock cambia: repetir antes de pedir |
