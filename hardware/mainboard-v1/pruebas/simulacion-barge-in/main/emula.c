/* QEMU no ejecuta recip0.s ni rsqrt0.s en el ESP32-S3. Se emulan aqui con enteros:
 * el manejador no puede usar registros FP, porque siguen siendo los de la tarea. */
#include <stdint.h>
#include "esp_rom_sys.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "xtensa_api.h"
#include "xtensa_context.h"

volatile uint32_t emuladas;

#define R(n) case n: asm volatile("rfr %0, f" #n : "=r"(v)); break;
#define W(n) case n: asm volatile("wfr f" #n ", %0" :: "r"(v)); break;
#define TODOS(X) X(0) X(1) X(2) X(3) X(4) X(5) X(6) X(7) X(8) X(9) X(10) X(11) X(12) X(13) X(14) X(15)

static inline __attribute__((always_inline)) uint32_t leer(int n) { uint32_t v = 0; switch (n) { TODOS(R) } return v; }
static inline __attribute__((always_inline)) void escribir(int n, uint32_t v) { switch (n) { TODOS(W) } }

static IRAM_ATTR uint32_t inv(uint32_t x)
{
    uint32_t s = x & 0x80000000, e = (x >> 23) & 255, m = (x & 0x7fffff) | 0x800000;
    if (e == 0) return s | 0x7f800000;
    if (e == 255) return s;
    uint32_t q = (uint32_t)((1ULL << 47) / m);
    int E = 253 - (int)e;
    if (q >> 24) { q >>= 1; E++; }
    return E <= 0 ? s : s | ((uint32_t)E << 23) | (q & 0x7fffff);
}

static IRAM_ATTR uint32_t invraiz(uint32_t x)
{
    int e = (x >> 23) & 255, k = e - 150;
    uint64_t m = (x & 0x7fffff) | 0x800000;
    if (e == 0) return 0x7f800000;
    if (x >> 31) return 0x7fc00000;
    if (e == 255) return 0;
    if (k & 1) { m <<= 1; k--; }
    uint64_t a = (1ULL << 62) / m, q = 0;
    for (uint64_t b = 1ULL << 31; b; b >>= 1) if ((q | b) * (q | b) <= a) q |= b;
    int E = 150 - 31 - k / 2;
    while (q < 0x800000) { q <<= 1; E--; }
    return ((uint32_t)E << 23) | ((uint32_t)q & 0x7fffff);
}

static IRAM_ATTR void ilegal(XtExcFrame *f)
{
    uint32_t w0 = *(uint32_t *)(f->pc & ~3), w1 = *(uint32_t *)((f->pc & ~3) + 4);
    uint32_t op = (uint32_t)((((uint64_t)w1 << 32) | w0) >> (8 * (f->pc & 3))) & 0xffffff;
    uint32_t tipo = op & 0xff00ff;
    if (tipo != 0xfa0080 && tipo != 0xfa00a0) {
        esp_rom_printf("Guru: instruccion no emulada %06x en %08x\n", op, f->pc);
        for (;;) {}
    }
    uint32_t cp, uno = 1;
    asm volatile("rsr.cpenable %0" : "=r"(cp));
    asm volatile("wsr.cpenable %0\n rsync" :: "r"(uno));
    uint32_t v = leer((op >> 8) & 15);
    escribir((op >> 12) & 15, tipo == 0xfa0080 ? inv(v) : invraiz(v));
    asm volatile("wsr.cpenable %0\n rsync" :: "r"(cp));
    emuladas++;
    f->pc += 3;
    if (f->pc == f->lend && f->lcount) { f->lcount--; f->pc = f->lbeg; }
}

static void poner(void *t) { xt_set_exception_handler(EXCCAUSE_ILLEGAL, ilegal); xTaskNotifyGive((TaskHandle_t)t); vTaskDelete(NULL); }

void emula_iniciar(void)
{
    for (int c = 0; c < 2; c++) {
        xTaskCreatePinnedToCore(poner, "emula", 3072, xTaskGetCurrentTaskHandle(), 10, NULL, c);
        ulTaskNotifyTake(pdTRUE, portMAX_DELAY);
    }
}
