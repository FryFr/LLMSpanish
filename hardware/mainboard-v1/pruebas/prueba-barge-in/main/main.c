/* Prueba de barge-in en protoboard. Guia: ../../prueba-barge-in.md
 *
 * Todo se mide en muestras de 16 kHz contadas desde el arranque. La muestra i del microfono y la
 * muestra i escrita al parlante usan el mismo contador; la referencia del AEC es tx[i - retardo].
 */
#include <math.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/param.h>

#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "esp_afe_sr_iface.h"
#include "esp_afe_sr_models.h"
#include "esp_check.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_rom_crc.h"
#include "esp_system.h"
#include "esp_vadn_models.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/stream_buffer.h"
#include "freertos/task.h"
#include "mbedtls/base64.h"
#include "model_path.h"

/* Mismos GPIO que pinout.csv de la placa. */
#define PIN_BCLK GPIO_NUM_4
#define PIN_WS   GPIO_NUM_5
#define PIN_MIC  GPIO_NUM_6
#define PIN_SPK  GPIO_NUM_7
#define PIN_AMP  GPIO_NUM_15

#define FS          16000
#define BLOQUE      160                 /* 10 ms */
#define DMA_BLOQUES 4                   /* 40 ms entre escribir una muestra y que suene */
#define PRECARGA    (BLOQUE * DMA_BLOQUES)
#define TX_ANILLO   4096                /* potencia de 2; limita el retardo */
#define REC_MUESTRAS (40 * FS)
#define CHIRP_N     1600                /* 100 ms */
#define VOLCADO_N   256                 /* muestras por linea */
#define SIN_FIN     UINT32_MAX

typedef struct {
    bool voz;
    uint32_t ahora, salida;
    float dbfs;
} evento_t;

extern const uint8_t voz_ini[] asm("_binary_voz_raw_start");
extern const uint8_t voz_fin[] asm("_binary_voz_raw_end");

static const char *TAG = "prueba";
static i2s_chan_handle_t s_tx, s_rx;
static const esp_afe_sr_iface_t *s_afe;
static esp_afe_sr_data_t *s_afe_d;
static StreamBufferHandle_t s_feed;
static QueueHandle_t s_eventos;
static int16_t *s_mic, *s_ref, *s_sal;  /* grabacion circular en PSRAM */
static int16_t s_chirp[CHIRP_N];

static atomic_uint s_i;                 /* muestras de microfono procesadas */
static atomic_uint s_out;               /* muestras entregadas por el AFE */
static atomic_uint s_rec_ini;           /* primera muestra valida de la grabacion */
static atomic_uint s_rec_fin = SIN_FIN; /* con valor: grabacion congelada en esa muestra */
static atomic_uint s_retardo = PRECARGA;
static atomic_uint s_ovf_tx, s_ovf_rx, s_descartes, s_err_fetch;
static atomic_uint s_pico, s_saturadas;
static atomic_uint s_rb_min = 100;      /* minimo libre de la cola del AFE, en % */
static atomic_int s_gan_bits = 2;       /* ganancia digital del microfono: 6 dB por bit */
static atomic_int s_vol_db = -20;
static atomic_bool s_play, s_detener, s_chirp_pedido, s_vad;
static atomic_uint s_chirp_en;
static int s_aec = 1;

/* ---------- Audio ---------- */

static bool IRAM_ATTR al_desbordar(i2s_chan_handle_t c, i2s_event_data_t *e, void *contador)
{
    atomic_fetch_add((atomic_uint *)contador, 1);
    return false;
}

static void iniciar_i2s(void)
{
    i2s_chan_config_t cc = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    cc.dma_desc_num = DMA_BLOQUES;
    cc.dma_frame_num = BLOQUE;
    ESP_ERROR_CHECK(i2s_new_channel(&cc, &s_tx, &s_rx));

    i2s_std_config_t cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(FS),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED,
            .bclk = PIN_BCLK,
            .ws = PIN_WS,
            .dout = PIN_SPK,
            .din = PIN_MIC,
        },
    };
    cfg.clk_cfg.mclk_multiple = I2S_MCLK_MULTIPLE_512; /* MCLK/BCLK = 8; el RX interno exige >= 4 */
    /* El segundo canal que se inicia queda como esclavo interno del primero: debe ser RX. */
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(s_tx, &cfg));
    ESP_ERROR_CHECK(i2s_channel_init_std_mode(s_rx, &cfg));

    i2s_event_callbacks_t cb_tx = {.on_send_q_ovf = al_desbordar};
    i2s_event_callbacks_t cb_rx = {.on_recv_q_ovf = al_desbordar};
    ESP_ERROR_CHECK(i2s_channel_register_event_callback(s_tx, &cb_tx, (void *)&s_ovf_tx));
    ESP_ERROR_CHECK(i2s_channel_register_event_callback(s_rx, &cb_rx, (void *)&s_ovf_rx));

    static const int32_t ceros[BLOQUE];
    for (int b = 0; b < DMA_BLOQUES; b++) {
        size_t n = 0;
        ESP_ERROR_CHECK(i2s_channel_preload_data(s_tx, ceros, sizeof(ceros), &n));
        ESP_ERROR_CHECK(n == sizeof(ceros) ? ESP_OK : ESP_FAIL);
    }
}

static void crear_chirp(void)
{
    const float f0 = 300, f1 = 6000, dur = (float)CHIRP_N / FS;
    for (int k = 0; k < CHIRP_N; k++) {
        float t = (float)k / FS;
        float fase = 2 * (float)M_PI * (f0 * t + (f1 - f0) * t * t / (2 * dur));
        float ventana = 0.5f - 0.5f * cosf(2 * (float)M_PI * k / (CHIRP_N - 1));
        s_chirp[k] = (int16_t)(26000 * ventana * sinf(fase));
    }
}

static int16_t voz_muestra(size_t k)
{
    return (int16_t)(voz_ini[2 * k] | (voz_ini[2 * k + 1] << 8));
}

static bool grabable(uint32_t i)
{
    return i < atomic_load(&s_rec_fin);
}

static void tarea_audio(void *arg)
{
    static int32_t rx[BLOQUE], tx[BLOQUE];
    static int16_t anillo[TX_ANILLO];
    static int16_t mr[2 * BLOQUE];
    const size_t voz_n = (voz_fin - voz_ini) / 2;
    size_t voz_k = 0;
    int chirp_k = CHIRP_N;
    float g = 0;
    uint32_t i = 0;

    /* RX primero: queda esperando el reloj de TX y ambos arrancan en la misma trama. */
    ESP_ERROR_CHECK(i2s_channel_enable(s_rx));
    ESP_ERROR_CHECK(i2s_channel_enable(s_tx));

    for (;;) {
        size_t n = 0;
        if (i2s_channel_read(s_rx, rx, sizeof(rx), &n, portMAX_DELAY) != ESP_OK || n != sizeof(rx)) {
            atomic_fetch_add(&s_ovf_rx, 1);
            continue;
        }

        if (atomic_exchange(&s_chirp_pedido, false)) {
            chirp_k = 0;
            atomic_store(&s_chirp_en, i);
        }
        const bool play = atomic_load(&s_play);
        const float vol = powf(10.0f, atomic_load(&s_vol_db) / 20.0f);
        const float meta = play ? vol : 0;
        const int bits = 16 - atomic_load(&s_gan_bits);
        const uint32_t d = atomic_load(&s_retardo);
        uint32_t pico = atomic_load(&s_pico), sat = 0;

        for (int k = 0; k < BLOQUE; k++) {
            g += (meta - g) * 0.01f; /* rampa de unos 6 ms para no hacer clic */
            float x = 0;
            if (chirp_k < CHIRP_N) {
                x = s_chirp[chirp_k++] * vol;
            } else if (play || g > 1e-4f) {
                x = voz_muestra(voz_k) * g;
                voz_k = voz_k + 1 < voz_n ? voz_k + 1 : 0;
            }
            const int16_t salida = (int16_t)lrintf(x);
            anillo[(i + k) % TX_ANILLO] = salida; /* despues del volumen: es lo que suena */
            tx[k] = (int32_t)salida * 65536;

            int32_t m = rx[k] >> bits;
            if (m > INT16_MAX || m < INT16_MIN) {
                m = m > 0 ? INT16_MAX : INT16_MIN;
                sat++;
            }
            if ((uint32_t)abs(m) > pico) {
                pico = abs(m);
            }
            const int16_t r = (i + k) >= d ? anillo[(i + k - d) % TX_ANILLO] : 0;
            mr[2 * k] = (int16_t)m;
            mr[2 * k + 1] = r;
            if (grabable(i + k)) {
                s_mic[(i + k) % REC_MUESTRAS] = (int16_t)m;
                s_ref[(i + k) % REC_MUESTRAS] = r;
            }
        }
        if (i2s_channel_write(s_tx, tx, sizeof(tx), &n, pdMS_TO_TICKS(100)) != ESP_OK) {
            atomic_fetch_add(&s_ovf_tx, 1);
        }
        atomic_store(&s_pico, pico);
        atomic_fetch_add(&s_saturadas, sat);

        /* Bloque entero o nada: un envio parcial cruzaria microfono y referencia. */
        if (xStreamBufferSpacesAvailable(s_feed) >= sizeof(mr)) {
            xStreamBufferSend(s_feed, mr, sizeof(mr), 0);
        } else {
            atomic_fetch_add(&s_descartes, 1);
        }
        i += BLOQUE;
        atomic_store(&s_i, i);
    }
}

/* ---------- AFE: AEC + VADNet ---------- */

static void iniciar_afe(void)
{
    srmodel_list_t *modelos = esp_srmodel_init("model");
    char *vad = modelos ? esp_srmodel_filter(modelos, ESP_VADN_PREFIX, NULL) : NULL;
    if (!vad) {
        ESP_LOGE(TAG, "No hay modelo VADNet en la particion 'model'");
        abort();
    }
    afe_config_t *c = afe_config_init("MR", modelos, AFE_TYPE_FD, AFE_MODE_HIGH_PERF);
    ESP_ERROR_CHECK(c ? ESP_OK : ESP_FAIL);
    c->aec_init = true;
    c->wakenet_init = false;
    c->vad_init = true;
    c->vad_model_name = vad;
    c->vad_min_speech_ms = 128;
    c->vad_min_noise_ms = 1000;
    c->vad_mute_playback = false; /* con true ignoraria la voz del usuario mientras el robot habla */
    c->memory_alloc_mode = AFE_MEMORY_ALLOC_MORE_PSRAM;
    c = afe_config_check(c);
    afe_config_print(c);

    s_afe = esp_afe_handle_from_config(c);
    s_afe_d = s_afe ? s_afe->create_from_config(c) : NULL;
    ESP_ERROR_CHECK(s_afe_d ? ESP_OK : ESP_FAIL);
    ESP_ERROR_CHECK(s_afe->get_feed_channel_num(s_afe_d) == 2 ? ESP_OK : ESP_FAIL);
    s_afe->print_pipeline(s_afe_d);
}

static void tarea_feed(void *arg)
{
    const size_t bytes = s_afe->get_feed_chunksize(s_afe_d) * 2 * sizeof(int16_t);
    int16_t *buf = heap_caps_malloc(bytes, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    ESP_ERROR_CHECK(buf ? ESP_OK : ESP_ERR_NO_MEM);
    for (;;) {
        size_t n = 0;
        while (n < bytes) {
            n += xStreamBufferReceive(s_feed, (uint8_t *)buf + n, bytes - n, portMAX_DELAY);
        }
        s_afe->feed(s_afe_d, buf);
    }
}

static void tarea_fetch(void *arg)
{
    bool voz = false;
    uint32_t out = 0;
    for (;;) {
        afe_fetch_result_t *r = s_afe->fetch_with_delay(s_afe_d, portMAX_DELAY);
        if (!r || r->ret_value == ESP_FAIL) {
            atomic_fetch_add(&s_err_fetch, 1);
            vTaskDelay(1);
            continue;
        }
        const int n = r->data_size / sizeof(int16_t);
        for (int k = 0; k < n; k++) {
            if (grabable(out + k)) {
                s_sal[(out + k) % REC_MUESTRAS] = r->data[k];
            }
        }
        out += n;
        atomic_store(&s_out, out);

        const unsigned libre = (unsigned)(r->ringbuff_free_pct * 100);
        if (libre < atomic_load(&s_rb_min)) {
            atomic_store(&s_rb_min, libre);
        }
        const bool ahora = r->vad_state == VAD_SPEECH;
        if (ahora != voz) {
            voz = ahora;
            atomic_store(&s_vad, voz);
            if (voz && atomic_load(&s_detener)) {
                atomic_store(&s_play, false);
            }
            /* La hora se toma aqui; imprimir va en otra tarea para no frenar al AFE. */
            evento_t e = {voz, atomic_load(&s_i), out, r->data_volume};
            xQueueSend(s_eventos, &e, 0);
        }
    }
}

static void tarea_eventos(void *arg)
{
    evento_t e;
    for (;;) {
        xQueueReceive(s_eventos, &e, portMAX_DELAY);
        printf("EV vad %d %" PRIu32 " %" PRIu32 " %.1f\n", e.voz, e.ahora, e.salida, e.dbfs);
    }
}

/* ---------- Comandos ---------- */

static void cmd_estado(void)
{
    printf("OK estado i=%u out=%u vad=%d play=%d vol=%d aec=%d detener=%d retardo=%u gan=%d rec_ini=%u "
           "rec_fin=%u pico=%u sat=%u ovf_tx=%u ovf_rx=%u descartes=%u err_fetch=%u rb_min=%u "
           "psram=%u interna=%u\n",
           atomic_load(&s_i), atomic_load(&s_out), atomic_load(&s_vad), atomic_load(&s_play),
           atomic_load(&s_vol_db), s_aec,
           atomic_load(&s_detener), atomic_load(&s_retardo), atomic_load(&s_gan_bits),
           atomic_load(&s_rec_ini), atomic_load(&s_rec_fin), atomic_load(&s_pico),
           atomic_load(&s_saturadas), atomic_load(&s_ovf_tx), atomic_load(&s_ovf_rx),
           atomic_load(&s_descartes), atomic_load(&s_err_fetch), atomic_load(&s_rb_min),
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM),
           (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL));
}

static void cmd_congelar(void)
{
    if (atomic_load(&s_rec_fin) == SIN_FIN) {
        atomic_store(&s_rec_fin, atomic_load(&s_i) + BLOQUE);
    }
    const uint32_t fin = atomic_load(&s_rec_fin);
    /* La salida del AFE llega con atraso: esperar a que complete la misma ventana. */
    for (int k = 0; k < 200 && (atomic_load(&s_out) < fin || atomic_load(&s_i) < fin); k++) {
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    uint32_t ini = atomic_load(&s_rec_ini);
    if (fin > REC_MUESTRAS && ini < fin - REC_MUESTRAS) {
        ini = fin - REC_MUESTRAS;
    }
    if (atomic_load(&s_out) < fin) {
        printf("ERR congelar: el AFE no avanza\n");
        return;
    }
    printf("OK congelar %" PRIu32 " %" PRIu32 "\n", ini, fin);
}

static void cmd_seguir(void)
{
    if (atomic_load(&s_rec_fin) != SIN_FIN) {
        atomic_store(&s_rec_fin, SIN_FIN);
        atomic_store(&s_rec_ini, atomic_load(&s_i) + 2 * BLOQUE);
    }
    printf("OK seguir %u\n", atomic_load(&s_rec_ini));
}

static void cmd_volcar(uint32_t ini, uint32_t n)
{
    static int16_t b[3 * VOLCADO_N];
    static unsigned char txt[4 * sizeof(b) / 3 + 8];
    const uint32_t fin = atomic_load(&s_rec_fin);
    const uint32_t base = fin > REC_MUESTRAS ? fin - REC_MUESTRAS : 0;
    if (fin == SIN_FIN || n > REC_MUESTRAS || ini < base || ini < atomic_load(&s_rec_ini) || ini + n > fin) {
        printf("ERR volcar: primero congelar, y pedir un rango valido\n");
        return;
    }
    for (uint32_t p = ini; p < ini + n; p += VOLCADO_N) {
        const uint32_t m = MIN(VOLCADO_N, ini + n - p);
        for (uint32_t k = 0; k < m; k++) {
            const uint32_t q = (p + k) % REC_MUESTRAS;
            b[3 * k] = s_mic[q];
            b[3 * k + 1] = s_ref[q];
            b[3 * k + 2] = s_sal[q];
        }
        const size_t bytes = m * 3 * sizeof(int16_t);
        size_t largo = 0;
        mbedtls_base64_encode(txt, sizeof(txt), &largo, (const unsigned char *)b, bytes);
        printf("D %" PRIu32 " %08" PRIx32 " %s\n", p, esp_rom_crc32_le(0, (const uint8_t *)b, bytes), txt);
    }
    printf("OK volcar %" PRIu32 " %" PRIu32 "\n", ini, n);
}

static void ejecutar(const char *l)
{
    int v;
    float f;
    unsigned a, b;
    if (!strcmp(l, "estado")) {
        cmd_estado();
    } else if (sscanf(l, "play %d", &v) == 1) {
        atomic_store(&s_play, v != 0);
        printf("OK play %d\n", v != 0);
    } else if (sscanf(l, "vol %d", &v) == 1 && v <= 0 && v >= -60) {
        atomic_store(&s_vol_db, v);
        printf("OK vol %d\n", v);
    } else if (sscanf(l, "gan %d", &v) == 1 && v >= 0 && v <= 5) {
        atomic_store(&s_gan_bits, v);
        printf("OK gan %d\n", v);
    } else if (sscanf(l, "aec %d", &v) == 1) {
        const int r = v ? s_afe->enable_aec(s_afe_d) : s_afe->disable_aec(s_afe_d);
        if (r != (v != 0)) {
            printf("ERR aec: el AFE respondio %d\n", r);
            return;
        }
        s_aec = r;
        printf("OK aec %d\n", r);
    } else if (sscanf(l, "detener %d", &v) == 1) {
        atomic_store(&s_detener, v != 0);
        printf("OK detener %d\n", v != 0);
    } else if (sscanf(l, "retardo %d", &v) == 1 && v >= 0 && v <= TX_ANILLO - BLOQUE) {
        atomic_store(&s_retardo, v);
        printf("OK retardo %d\n", v);
    } else if (sscanf(l, "umbral %f", &f) == 1) {
        printf(s_afe->set_vadnet_threshold(s_afe_d, f) == 1 ? "OK umbral %.3f\n" : "ERR umbral %.3f\n", f);
    } else if (sscanf(l, "energia %f", &f) == 1) {
        printf(s_afe->set_vad_energy_threshold(s_afe_d, f) == 1 ? "OK energia %.1f\n" : "ERR energia %.1f\n", f);
    } else if (!strcmp(l, "chirp")) {
        atomic_store(&s_chirp_pedido, true);
        while (atomic_load(&s_chirp_pedido)) {
            vTaskDelay(1);
        }
        vTaskDelay(pdMS_TO_TICKS(20));
        printf("OK chirp %u\n", atomic_load(&s_chirp_en));
    } else if (!strcmp(l, "limpiar")) {
        atomic_store(&s_pico, 0);
        atomic_store(&s_saturadas, 0);
        printf("OK limpiar\n");
    } else if (!strcmp(l, "congelar")) {
        cmd_congelar();
    } else if (!strcmp(l, "seguir")) {
        cmd_seguir();
    } else if (sscanf(l, "volcar %u %u", &a, &b) == 2) {
        cmd_volcar(a, b);
    } else if (!strcmp(l, "reset")) {
        printf("OK reset\n");
        fflush(stdout);
        vTaskDelay(pdMS_TO_TICKS(100));
        gpio_set_level(PIN_AMP, 0);
        esp_restart();
    } else {
        printf("ERR comando: %s\n", l);
    }
}

static void tarea_comandos(void *arg)
{
    char l[80];
    size_t n = 0;
    for (;;) {
        char c;
        if (usb_serial_jtag_read_bytes(&c, 1, portMAX_DELAY) != 1) {
            continue;
        }
        if (c == '\n' || c == '\r') {
            l[n] = 0;
            if (n) {
                ejecutar(l);
                fflush(stdout);
            }
            n = 0;
        } else if (n < sizeof(l) - 1) {
            l[n++] = c;
        }
    }
}

static int16_t *pista(void)
{
    int16_t *p = heap_caps_calloc(REC_MUESTRAS, sizeof(int16_t), MALLOC_CAP_SPIRAM);
    if (!p) {
        ESP_LOGE(TAG, "PSRAM insuficiente: se necesita un modulo R8");
        abort();
    }
    return p;
}

void app_main(void)
{
    /* Amplificador apagado hasta que haya reloj I2S. */
    ESP_ERROR_CHECK(gpio_set_level(PIN_AMP, 0));
    ESP_ERROR_CHECK(gpio_set_direction(PIN_AMP, GPIO_MODE_OUTPUT));

    usb_serial_jtag_driver_config_t usb = {.tx_buffer_size = 8192, .rx_buffer_size = 256};
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&usb));
    usb_serial_jtag_vfs_use_driver();

    crear_chirp();
    iniciar_afe();
    s_mic = pista();
    s_ref = pista();
    s_sal = pista();
    s_feed = xStreamBufferCreate(4096 * 2 * sizeof(int16_t), 1); /* 256 ms */
    s_eventos = xQueueCreate(32, sizeof(evento_t));
    ESP_ERROR_CHECK(s_feed && s_eventos ? ESP_OK : ESP_ERR_NO_MEM);
    iniciar_i2s();

    BaseType_t ok = pdPASS;
    ok &= xTaskCreatePinnedToCore(tarea_fetch, "fetch", 8192, NULL, 8, NULL, 1);
    ok &= xTaskCreatePinnedToCore(tarea_feed, "feed", 8192, NULL, 10, NULL, 0);
    ok &= xTaskCreatePinnedToCore(tarea_eventos, "eventos", 4096, NULL, 4, NULL, 1);
    ok &= xTaskCreatePinnedToCore(tarea_audio, "audio", 4096, NULL, 20, NULL, 1);
    ESP_ERROR_CHECK(ok == pdPASS ? ESP_OK : ESP_ERR_NO_MEM);

    vTaskDelay(pdMS_TO_TICKS(100));
    gpio_set_level(PIN_AMP, 1); /* alto por 2 kohm: canal izquierdo */
    esp_log_level_set("*", ESP_LOG_WARN);
    ok = xTaskCreatePinnedToCore(tarea_comandos, "comandos", 6144, NULL, 3, NULL, 1);
    ESP_ERROR_CHECK(ok == pdPASS ? ESP_OK : ESP_ERR_NO_MEM);
    printf("LISTO\n");
}
