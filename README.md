<div align="center">

# 🐱 Michibot

### Un gato de escritorio que conversa en español latinoamericano

*Te escucha, te entiende y busca responder en menos de un segundo.*

[![Python](https://img.shields.io/badge/python-3.12%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![ESP32-S3](https://img.shields.io/badge/ESP32--S3-en%20dise%C3%B1o-E7352C?logo=espressif&logoColor=white)](hardware/mainboard-v1/ESTADO.md)
[![KiCad](https://img.shields.io/badge/KiCad-10-314CB0?logo=kicad&logoColor=white)](hardware/mainboard-v1/)

**[Estado](#-estado-actual) · [Cómo funciona](#-cómo-funciona) · [Probarlo](#-probarlo-en-tu-computador) · [Hardware](#-hardware) · [Roadmap](#-roadmap) · [Contribuir](#-contribuir)**

</div>

---

## 💡 De qué se trata

En muchos asistentes de voz caseros pasan varios segundos entre que terminas de hablar y escuchas la primera palabra. Con esa pausa, la conversación se siente como hablarle a una máquina.

Michibot busca que esa primera palabra suene en **menos de 900 ms** cuando tiene que pensar, y en **menos de 200 ms** cuando ya conoce la respuesta. Lo intenta con tres ideas:

- **No llamar al LLM si no hace falta.** Un router resuelve los saludos y las preguntas simples sin él.
- **Transmitir todo por partes.** La voz empieza a sonar antes de que el texto esté completo.
- **Mantener las conexiones abiertas.** La primera respuesta no espera a que se abra la conexión de voz.

El proyecto parte de las ideas de [ElectronBot](https://github.com/peng-zhihui/ElectronBot) (cuerpo, servos y pantalla) y de los asistentes de voz de Espressif con ESP32-S3, como [ESP-BOX](https://github.com/espressif/esp-box).

## 📍 Estado actual

**Hoy puedes conversar con Michi desde tu computador.** El robot físico todavía está en diseño.

| Parte | Estado |
|---|---|
| Backend de voz, en modo cloud | ✅ Funciona |
| Cliente de escritorio, con micrófono y parlantes | ✅ Funciona |
| Detección automática de cuándo terminas de hablar | ✅ Funciona |
| Búsqueda en internet | ✅ Funciona. Opcional, con una clave de Tavily |
| Interrumpir a Michi mientras habla | 🟡 El backend lo soporta. En el cliente se hace con una tecla y solo en Windows |
| Wake word "Hola Michi" | 🟡 Modelo entrenado, sin integrar. Por ahora se usa "hey jarvis" |
| Modo local, sin nube | 🟡 Hay adaptadores para Whisper, Ollama y Piper, pero el servidor aún no los usa |
| Placa principal | 🟡 Esquemático en borrador. **No apta para fabricar** |
| Firmware del robot | ⏳ Solo existe el de la prueba de audio, sin probar en una placa real |
| Cuerpo, servos y pantalla | ⏳ Pendiente |

## 🧠 Cómo funciona

```mermaid
flowchart LR
    mic["🎙️ Cliente<br/>micrófono"] -->|"audio PCM 16 kHz"| stt["STT<br/>Deepgram Nova-3"]
    stt --> router{"Intent<br/>Router"}
    router -->|T1| wav["Audio pregrabado"]
    router -->|T2| tpl["Plantilla<br/>hora y fecha"]
    router -->|T3| llm["LLM<br/>Groq Llama 3.3 70B"]
    llm <-.->|"si hace falta"| web["Búsqueda web<br/>Tavily"]
    tpl --> tts["TTS<br/>Cartesia Sonic"]
    llm --> tts
    wav --> spk["🔊 Cliente<br/>parlante"]
    tts --> spk
```

El cliente y el servidor hablan por un solo WebSocket, con el contrato de [`docs/protocol.md`](docs/protocol.md). El robot usará ese mismo contrato.

### Los tres niveles de respuesta

| Nivel | Cuándo se usa | Primer audio (p50) | Costo por turno |
|---|---|---:|---:|
| **T1** · Pregrabada | Saludos, despedidas, agradecimientos y otras frases conocidas | ~15 ms | $0 |
| **T2** · Plantilla | Preguntas por la hora o la fecha | ~235 ms | ~US$0,0019 |
| **T3** · LLM | Todo lo demás | ~586 ms | ~US$0,0065 |

Son mediciones de la primera semana del proyecto, desde Latinoamérica, con red doméstica y sin búsqueda web. Tus números dependerán de tu conexión: puedes sacarlos con [`scripts/metrics.py`](scripts/metrics.py).

El objetivo es que más del 60 % de los turnos se resuelvan en T1 o T2.

## 🚀 Probarlo en tu computador

**Necesitas:**

- Python 3.12 o superior y [uv](https://github.com/astral-sh/uv)
- Micrófono y parlantes. Con audífonos evitas que Michi se escuche a sí mismo
- Claves de [Deepgram](https://deepgram.com), [Groq](https://console.groq.com) y [Cartesia](https://cartesia.ai). La guía está en [`docs/cloud-providers.md`](docs/cloud-providers.md)
- Opcional: una clave de [Tavily](https://tavily.com) para buscar en internet

**1. Instala**

```bash
git clone https://github.com/FryFr/LLMSpanish.git
cd LLMSpanish
uv sync
cp env.example.txt .env
```

**2. Configura.** Abre `.env` y completa las claves:

```dotenv
DEEPGRAM_API_KEY=...
GROQ_API_KEY=...
CARTESIA_API_KEY=...
TAVILY_API_KEY=...   # opcional: agrega esta línea para activar la búsqueda web
```

**3. Arranca el servidor**

```bash
uv run uvicorn electronbot_es.server.app:app --host 127.0.0.1 --port 8000
```

**4. En otra terminal, abre el cliente**

```bash
uv run python -m electronbot_es.mock.mock_esp32
```

Presiona ENTER y habla. El cliente detecta solo cuándo terminaste.

<details>
<summary><b>Opciones del cliente</b></summary>

| Opción | Para qué sirve | Por defecto |
|---|---|---|
| `--wake-word` | Activarlo por voz, diciendo "hey jarvis" | Apagado |
| `--wake-threshold` | Sensibilidad del wake word, de 0 a 1. Más bajo detecta más fácil, con más falsos | `0.4` |
| `--silence-ms` | Cuánto silencio marca el final de tu frase | `700` |
| `--vad-aggressiveness` | Qué tan estricto es el detector de voz, de 0 a 3 | `2` |

</details>

### Métricas y pruebas

```bash
uv run python scripts/metrics.py --last 20   # latencia y costo de tus últimos turnos
uv run pytest tests                          # pruebas del backend, sin claves ni internet
```

## 🔧 Hardware

La placa principal usa un solo **ESP32-S3** para audio, Wi-Fi, pantalla y servos. Se diseña en KiCad 10.

[![Esquemático de la placa principal v1](hardware/mainboard-v1/salidas/esquematico.png)](hardware/mainboard-v1/salidas/mainboard-v1.pdf)

| Bloque | Pieza |
|---|---|
| Procesador | ESP32-S3-WROOM-1-N16R8 (16 MB de flash, 8 MB de PSRAM) |
| Audio | Micrófono I2S y amplificador MAX98357A, con parlante de 4 Ω |
| Pantalla | GC9A01 redonda, por conector |
| Movimiento | Seis servos RC de 5 V |
| Alimentación | 5 V / 5 A externos. El USB-C solo programa y alimenta la lógica |

> [!WARNING]
> El esquemático es un borrador sin revisar por un ingeniero. **No lo mandes a fabricar.** El diseño de la placa física no empieza hasta comprobar, en protoboard, que Michi puede oírte mientras habla.

- [Estado y siguiente paso](hardware/mainboard-v1/ESTADO.md)
- [Decisiones de diseño, con sus fuentes](hardware/mainboard-v1/docs/decisiones.md)
- [Revisión y riesgos conocidos](hardware/mainboard-v1/docs/revision.md)
- [Prueba de audio en protoboard](hardware/mainboard-v1/pruebas/prueba-barge-in.md) y su [lista de compras](hardware/mainboard-v1/pruebas/lista-compras.md)
- [Simulación de esa prueba en QEMU](hardware/mainboard-v1/pruebas/simulacion-barge-in/README.md)

## 🧱 Estructura del repositorio

```
├── src/electronbot_es/
│   ├── server/      FastAPI y el WebSocket /ws/voice
│   ├── core/        Orquestador, búsqueda web, personalidad, costos y métricas
│   ├── router/      Elección de T1, T2 o T3, frases conocidas y plantillas
│   ├── adapters/    Un archivo por proveedor de STT, LLM, TTS y búsqueda
│   └── mock/        Cliente de escritorio, detector de silencio y wake word
├── hardware/
│   └── mainboard-v1/   Esquemático, decisiones, datos y pruebas de la placa
├── assets/canned/   Audios pregrabados de T1
├── docs/            Protocolo, proveedores, hardware y roadmap
├── scripts/         Métricas, comparativas y generación de audios
└── tests/           Pruebas del backend
```

Cada proveedor implementa una interfaz común de [`core/protocols.py`](src/electronbot_es/core/protocols.py), así que cambiar uno no obliga a tocar el orquestador.

## 📈 Roadmap

- [x] Backend de voz, router y métricas
- [x] Corte automático por silencio y búsqueda web
- [ ] Integrar el wake word "Hola Michi"
- [ ] Probar en protoboard que Michi puede oírte mientras habla ← **siguiente paso del hardware**
- [ ] Diseñar y fabricar la placa
- [ ] Firmware: audio, Wi-Fi, pantalla y servos
- [ ] Cuerpo del robot e integración completa
- [ ] Cuentas, app móvil y lanzamiento

El plan original por semanas está en [`docs/roadmap.md`](docs/roadmap.md).

## 📚 Documentación

| Documento | Contenido |
|---|---|
| [`docs/protocol.md`](docs/protocol.md) | Contrato WebSocket v1. Está congelado |
| [`docs/cloud-providers.md`](docs/cloud-providers.md) | Cómo sacar las claves, y sus precios |
| [`docs/llm-benchmark.md`](docs/llm-benchmark.md) | Comparativa de modelos en español |
| [`docs/hardware.md`](docs/hardware.md) | Idea inicial del hardware. Para la placa v1 mandan sus [decisiones](hardware/mainboard-v1/docs/decisiones.md) |

## 🤝 Contribuir

El proyecto está en desarrollo activo. Lo que más ayuda ahora:

- **Revisión de hardware:** si diseñas placas, mira la [lista para revisores](hardware/mainboard-v1/docs/revision.md).
- **Frases de tu país:** el catálogo está en [`canned_responses.yaml`](src/electronbot_es/router/canned_responses.yaml).
- **Errores e ideas:** abre un [issue](https://github.com/FryFr/LLMSpanish/issues).

Antes de proponer un cambio de código, corre `uv run pytest tests`.

## 📜 Licencia

Todavía no hay un archivo de licencia. Hasta que se publique, consulta antes de reutilizar el código o los diseños.

<div align="center">

---

*Hecho con cariño en Latinoamérica. Si te gusta Michi, déjale una ⭐*

</div>
