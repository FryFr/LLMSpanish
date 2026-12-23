/* Pasa audio de la particion "audio" por el mismo AFE del firmware de barge-in.
 * Cabecera: "BRG1", n (muestras), aec (0/1); luego n pares int16 mic,ref. */
#include <inttypes.h>
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <sys/param.h>
#include "esp_afe_sr_iface.h"
#include "esp_afe_sr_models.h"
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "esp_partition.h"
#include "esp_vadn_models.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mbedtls/base64.h"
#include "model_path.h"

static const esp_afe_sr_iface_t *afe;
static esp_afe_sr_data_t *d;
static uint32_t out;

static bool sacar(TickType_t t)
{
    static unsigned char txt[8192];
    afe_fetch_result_t *r = afe->fetch_with_delay(d, t);
    if (!r || r->ret_value == ESP_FAIL) return false;
    size_t l = 0;
    if (mbedtls_base64_encode(txt, sizeof txt, &l, (unsigned char *)r->data, r->data_size)) abort();
    printf("F %" PRIu32 " %d %.1f %s\n", out, r->vad_state == VAD_SPEECH, r->data_volume, txt);
    out += r->data_size / 2;
    return true;
}

extern volatile uint32_t emuladas;
void emula_iniciar(void);

static void autoprueba(void)
{
    float peor_i = 0, peor_r = 0, peor_s = 0;
    for (float x = 1.7e-7f; x < 1e9f; x *= 1.37f) {
        volatile float v = x; float i, r;
        asm volatile("recip0.s %0, %1" : "=f"(i) : "f"(v));
        asm volatile("rsqrt0.s %0, %1" : "=f"(r) : "f"(v));
        float a = fabsf(i * v - 1), b = fabsf(r * r * v - 1), q = sqrtf(v), c = fabsf(q * q / v - 1);
        if (!(a <= peor_i)) peor_i = a;
        if (!(b <= peor_r)) peor_r = b;
        if (!(c <= peor_s)) peor_s = c;
    }
    printf("AUTOPRUEBA inv %.2e invraiz %.2e raiz %.2e\n", peor_i, peor_r, peor_s);
}

static void correr(void *arg)
{
    emula_iniciar();
    autoprueba();
    const esp_partition_t *p = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, 0x40, "audio");
    uint32_t h[3];
    ESP_ERROR_CHECK(esp_partition_read(p, 0, h, sizeof h));
    if (h[0] != 0x31475242) { printf("SIN AUDIO\n"); vTaskDelete(NULL); }
    srmodel_list_t *m = esp_srmodel_init("model");
    char *vad = m ? esp_srmodel_filter(m, ESP_VADN_PREFIX, NULL) : NULL;
    ESP_ERROR_CHECK(vad ? ESP_OK : ESP_FAIL);
    afe_config_t *c = afe_config_init("MR", m, AFE_TYPE_FD, AFE_MODE_HIGH_PERF);
    c->aec_init = true;
    c->wakenet_init = false;
    c->vad_init = true;
    c->vad_model_name = vad;
    c->vad_min_speech_ms = 128;
    c->vad_min_noise_ms = 1000;
    c->vad_mute_playback = false;
    c->memory_alloc_mode = AFE_MEMORY_ALLOC_MORE_PSRAM;
    c = afe_config_check(c);
    afe_config_print(c);
    afe = esp_afe_handle_from_config(c);
    d = afe->create_from_config(c);
    ESP_ERROR_CHECK(d ? ESP_OK : ESP_FAIL);
    afe->print_pipeline(d);
    if (!h[2]) printf("AEC %d\n", afe->disable_aec(d));
    const int nf = afe->get_feed_chunksize(d), ns = afe->get_fetch_chunksize(d);
    printf("INICIO n=%" PRIu32 " feed=%d fetch=%d canales=%d\n", h[1], nf, ns, afe->get_feed_channel_num(d));
    int16_t *b = heap_caps_malloc(nf * 4, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    uint32_t in = 0;
    while (in + nf <= h[1]) {
        ESP_ERROR_CHECK(esp_partition_read(p, 12 + in * 4, b, nf * 4));
        afe->feed(d, b);
        in += nf;
        /* Nunca mas de ~4 bloques en cola: nada se descarta aunque QEMU sea lento. */
        while (in - out > 4 * MAX(nf, ns)) if (!sacar(pdMS_TO_TICKS(20000))) { printf("ATASCO in=%" PRIu32 " out=%" PRIu32 "\n", in, out); break; }
    }
    while (sacar(pdMS_TO_TICKS(1000))) {}
    printf("FIN in=%" PRIu32 " out=%" PRIu32 " emuladas=%" PRIu32 "\n", in, out, emuladas);
    vTaskDelete(NULL);
}

void app_main(void)
{
    xTaskCreatePinnedToCore(correr, "correr", 12288, NULL, 5, NULL, 0);
}
