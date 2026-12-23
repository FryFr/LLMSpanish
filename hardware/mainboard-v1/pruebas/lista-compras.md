# Lista de compras: prueba de barge-in

Todo lo necesario para la prueba de `prueba-barge-in.md`, con tiendas de Colombia. Precios en pesos, consultados el **2026-12-23** en la página de cada tienda. Cambian: confirma precio, existencia y envío antes de pagar.

**No compres todavía** pantalla, servos ni la fuente de 5 V / 5 A. Esta prueba no los usa.

## Resumen: dos tiendas

Ninguna tienda consultada tiene todo. Con estas dos se cubre la lista, salvo que el parlante aparece **sin existencia**.

| Tienda | Qué pedir | Suma |
|---|---|---|
| **Dualtronica** (Pereira) | Tarjeta, micrófono y amplificador | $81.500 |
| **Didácticas Electrónicas** (Medellín) | Parlante, resistencias, capacitores, protoboards, cables | $40.324 |
| | **Total, sin envíos ni herramientas** | **$121.824** |

Opcional: un segundo micrófono (+$16.500, ver la sección 1) y herramientas (sección 4).

## Alimentación

**Para esta prueba no se compra ninguna fuente.** Todo se alimenta del cable USB que va del computador a la tarjeta:

- La tarjeta entrega 3,3 V al micrófono y 5 V al amplificador.
- El amplificador puede pedir unos 0,4 A a volumen máximo. Conecta el cable directo al computador, no a un concentrador USB sin fuente propia.
- Si la tarjeta se reinicia al subir el volumen, hace falta una fuente de 5 V aparte para el amplificador, con GND común. **No la unas al pin 5V mientras el USB esté conectado.**

**Para el robot final:** fuente externa de 5 V / 5 A. No la compres todavía.

## 1. Piezas principales

Las tres primeras están en una sola tienda, [Dualtronica](https://dualtronica.com) (Pereira, con venta en línea). Juntas suman **$81.500**, sin envío.

| ☐ | Cant. | Pieza | Dónde | Precio | Alternativa |
|---|---|---|---|---|---|
| ☐ | 1 | Tarjeta ESP32-S3 **N16R8**, tipo DevKitC-1, doble USB-C | [Dualtronica](https://dualtronica.com/tarjetas-desarrollo/1020-tarjeta-esp32-s3-n16r8-devkitc-44-pines-doble-usb-c.html), en existencia | $45.000 | [Waveshare N16R8 en Didácticas Electrónicas](https://www.didacticaselectronicas.com/shop/ws-28409-tarjeta-wifi-ble-esp32-s3-waveshare-esp32-s3-dev-kit-n16r8-52502), $44.506 |
| ☐ | 1 | Módulo de micrófono INMP441 | [Dualtronica](https://dualtronica.com/modulos/911-microfono-omnidireccional-inmp441-i2c.html), en existencia | $16.500 | [Tecnoelite](https://tecnoelite.co/p/inmp441-microfono-omnidireccional-interfaz-i2s-inmp441-mems-6c78a7bd), $22.300 |
| ☐ | +1 | Segundo INMP441, **opcional** | Igual que el anterior | $16.500 | |
| ☐ | 1 | Módulo amplificador MAX98357A | [Dualtronica](https://dualtronica.com/modulos/938-amplificador-audio-i2s-mono-max98357a-3w.html), en existencia | $20.000 | [RoosTech](https://roostech.co/sonido/modulo-amplificador-de-audio-digital-max98357a-i2s-clase-d-3w/) (Medellín), $17.000 |
| ☐ | 1 | Parlante de 4 Ω y 3 W, **con caja** | Ver la sección 2 | | |

Qué revisar:

- **Tarjeta:** debe decir **N16R8** o N8R8. Sin "R8" no tiene la memoria que necesita el cancelador de eco. Evita las versiones "CAM".
- **Micrófono:** la tienda lo titula "I2C", pero la descripción dice I2S, que es lo correcto.
- **Segundo micrófono:** sirve para comparar después uno contra dos. La prueba y su firmware usan **uno**; el de dos no está hecho.
- **Pines:** pide los módulos con los pines soldados. Si llegan sueltos, necesitas cautín y estaño.

## 2. El parlante: la pieza que más importa

En la simulación, la detección empezó a fallar cuando el parlante distorsionaba entre 5 % y 8 %. Espressif pide menos de 3 % por encima de 350 Hz a volumen máximo. Además, debe ser **el mismo que irá en el robot**: con otro, la prueba no vale.

| Opción | Dónde | Precio | A favor | En contra |
|---|---|---|---|---|
| **A. Con caja, 28 × 31 × 15 mm** | [Didácticas Electrónicas](https://www.didacticaselectronicas.com/shop/parl-4-3w-2831-parlante-con-altavoz-de-cavidad-4-ohm-3w-54401) (Medellín) | $9.151 | Barato, 4 Ω, conector PH2.0, cabe fácil en el robot | **Su página lo marca sin existencia**: pregunta a un asesor. No publica distorsión |
| **B. CQRobot con caja, 70 × 31 × 16 mm** | [CQRobot](https://www.cqrobot.com/product/CQRLB4O3W-A), importado | Ver en la página | El fabricante declara menos de 5 %, a 1 kHz y 0,5 W | Importación. Ocupa más espacio |
| **C. Adafruit 3351 con caja, 30 × 70 × 17 mm** | [Adafruit](https://www.adafruit.com/product/3351), agotado allí; preguntar a sus distribuidores. [Ficha](https://media.digikey.com/pdf/Data%20Sheets/Adafruit%20PDFs/3351_Web.pdf) | US$3,95 | El fabricante lo recomienda con el MAX98357A | Importación. La ficha no publica distorsión |

Recomendación: pregunta primero por la **A**. Si no hay, o si la prueba falla por distorsión, pide la **B**. Ninguna demuestra cumplir el 3 % que pide Espressif: eso lo dirá la prueba.

**No sirven:**

- Parlantes sueltos, sin caja, que son los más comunes en Mercado Libre.
- Los de 8 Ω: el diseño está calculado para 4 Ω.
- Los "hamburguesa" o Bluetooth: ya traen su propio amplificador.

## 3. Piezas pequeñas

Todas en Didácticas Electrónicas y marcadas en existencia. Suman **$31.174**, sin el parlante.

| ☐ | Necesitas | Compra | Pieza | Precio total | Nota |
|---|---|---|---|---|---|
| ☐ | 1 | 10 (1 paquete) | [Resistencia de 2 kΩ, 1/4 W](https://www.didacticaselectronicas.com/shop/r-2k-1-4w-resistencias-2k-1-4-w-paquete-de-10-unidades-35934) | $452 |  |
| ☐ | 1 | 10 (1 paquete) | [Resistencia de 100 kΩ, 1/4 W](https://www.didacticaselectronicas.com/shop/r-100k-1-4w-resistencias-100k-1-4-w-paquete-de-10-unidades-9593) | $452 |  |
| ☐ | 1 | 3 | [Capacitor electrolítico de 10 µF, 50 V](https://www.didacticaselectronicas.com/shop/ce10uf50v-capacitor-electrolitico-aluminio-10uf-50v-9525) | $261 | Tiene polaridad |
| ☐ | 2 | 5 | [Capacitor cerámico de 100 nF (0,1 µF), 50 V](https://www.didacticaselectronicas.com/shop/cc0-1uf50v-capacitor-ceramico-0-1uf-50v-104-10717) | $363 | Marcado "104" |
| ☐ | 2 | 2 | [Protoboard de 830 puntos](https://www.didacticaselectronicas.com/shop/proto102w-protoboard-blanco-830-puntos-de-insercion-9943) | $15.499 | La tarjeta es ancha: con una sola casi no quedan huecos libres a los lados |
| ☐ | ~20 | 30 (3 paquetes) | [Cables macho-macho de **10 cm**](https://www.didacticaselectronicas.com/shop/easy-cab-10-mm-10-cable-conexion-facil-dupont-m-m-10cm-10-unidades-colores-diferentes-43008) | $5.341 | Más largos dañan la señal de audio |
| ☐ | 1 | 1 | [Cable USB-C a USB-C **de datos**, 1 m](https://www.didacticaselectronicas.com/shop/jal-s0011-cable-de-datos-y-carga-tipo-c-a-tipo-c-macho-5a-carga-rapida-1m-53985) | $8.806 | Si ya tienes uno de datos, no lo compres |

## 4. Herramientas

Si no tienes ninguna, Dualtronica las lista. Precios leídos en su catálogo; existencia **NO VERIFICADA**.

| ☐ | Qué | Para qué | Precio |
|---|---|---|---|
| ☐ | [Multímetro UNI-T UT33C+](https://dualtronica.com/herramientas/98-multimetro-digital-uni-t-ut33cplus-temperatura.html) | **Obligatorio**: buscar cortos antes de conectar. Sirve cualquiera que mida continuidad y voltaje | $68.000 |
| ☐ | [Cautín de 60 W regulable](https://dualtronica.com/herramientas/581-cautin-soldador-60w-110v-con-temperatura-regulable-5-puntas-base.html) y [estaño](https://dualtronica.com/miscelanea/812-soldadura-de-estano-6040-08mm-tubo.html) | Solo si los módulos llegan con pines sueltos, o para el cable del parlante | $40.000 + $2.000 |
| ☐ | Cinta métrica | Marcar 1 m y la distancia entre micrófono y parlante | |
| ☐ | Espuma | Apoyar el micrófono sin vibraciones | |
| ☐ | App de sonómetro en el celular | Repetir siempre el mismo volumen | |

## 5. Al recibir las piezas

1. Confirma que el módulo metálico de la tarjeta diga **N16R8**.
2. Conecta la tarjeta sola por USB y mide que el pin **5V** entregue unos 5 V. En algunas tarjetas compatibles ese pin no recibe la energía del USB hasta unir un puente de soldadura (**NO VERIFICADO** para estas).
3. Sigue `prueba-barge-in.md`, sección "Antes de energizar".

## Mensaje para Didácticas Electrónicas

Envíalo **antes de comprar**: si no hay parlante, conviene decidir el reemplazo primero.

> Hola. Necesito un parlante **con caja** de **4 Ω y 3 W** (referencia PARL-4-3W-2831). ¿Tienen existencia, y cuánto cuesta el envío a mi ciudad?
