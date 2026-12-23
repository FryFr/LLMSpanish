if(NOT EXISTS "${CMAKE_CURRENT_LIST_DIR}/voz.raw")
    message(FATAL_ERROR "Falta main/voz.raw. Ejecuta primero ./generar_voz.sh")
endif()

idf_component_register(SRCS "main.c"
                       PRIV_REQUIRES esp_driver_i2s esp_driver_gpio esp_driver_usb_serial_jtag
                                     mbedtls esp_timer
                       EMBED_FILES "voz.raw")
