#!/bin/bash
# Crea main/voz.raw (16 kHz, mono, 16 bits), la voz que reproduce el robot.
#   ./generar_voz.sh             usa la voz Paulina de macOS
#   ./generar_voz.sh archivo.wav usa tu propia grabacion o TTS
# voz.raw no se sube al repositorio.
set -euo pipefail
cd "$(dirname "$0")"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

if [ $# -ge 1 ]; then
    origen=$1
else
    origen=$tmp/voz.aiff
    say -v Paulina -o "$origen" "Hola, soy Michi. Hoy te voy a contar cómo funciona un robot de escritorio. \
Primero, un micrófono convierte tu voz en números, dieciséis mil veces por segundo. \
Después, un programa busca palabras en esos números y decide qué responder. \
Mientras yo hablo, mi parlante también llega al micrófono, y por eso me escucho a mí mismo. \
Para no confundirme, resto mi propia voz antes de buscar la tuya. \
Si me interrumpes, debería callarme enseguida y prestarte atención. \
¿Quieres que te cuente algo más? Puedo hablar del clima, de música, o de los planetas del sistema solar."
fi
afconvert -f WAVE -d LEI16@16000 -c 1 "$origen" "$tmp/voz.wav"
python3 -I - "$tmp/voz.wav" main/voz.raw <<'PY'
import array, sys, wave
with wave.open(sys.argv[1]) as w:
    assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
    x = array.array("h", w.readframes(w.getnframes()))
g = 29000 / max(1, max(map(abs, x)))  # pico a -1 dBFS
open(sys.argv[2], "wb").write(array.array("h", (int(v * g) for v in x)).tobytes())
PY
bytes=$(wc -c < main/voz.raw)
echo "main/voz.raw: $((bytes / 32000)) s"
[ "$bytes" -le 2500000 ] || { echo "Muy larga: usa menos de 78 s"; exit 1; }
