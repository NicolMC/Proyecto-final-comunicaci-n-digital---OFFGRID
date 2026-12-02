# Código fuente

Coloca aquí el código del proyecto con esta organización:

```
codigo/
├── firmware/
│   ├── main.py            # Firmware MicroPython (BLE + fragmentación + radio)
│   └── nrf24l01.py        # Controlador del nRF24L01+
├── pruebas/
│   ├── portadora_continua.py   # Portadora CW (canal 46, 0 dBm) para medir potencia
│   └── prueba_alcance.py       # Código de prueba de alcance del nRF24L01
└── app/
    └── App-Blu.aia        # Proyecto de MIT App Inventor (exportado)
```

**Configuración por nodo** (en `main.py`):

| Nodo   | `DEVICE_NAME` | `NODE_ID` |
|--------|---------------|-----------|
| Nodo A | `PICO_A`      | `1`       |
| Nodo B | `PICO_B`      | `2`       |
