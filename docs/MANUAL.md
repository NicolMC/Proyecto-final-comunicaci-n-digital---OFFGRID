# Manual de funcionamiento

## Requisitos
- **Hardware**: 2 × Raspberry Pi Pico 2 W, 2 × nRF24L01+, cables, USB o baterías externas, un teléfono/iPad con BLE por nodo.
- **Software**: Thonny + MicroPython para Pico 2 W, `nrf24l01.py`, `main.py` y la app App-Blu.

## Montaje
1. Conectar cada nRF24L01+ a su Pico según la tabla de conexiones del README, con VCC a 3V3(OUT) (pin 36) y **nunca a 5 V**.
2. Revisar con multímetro la continuidad de GND, VCC, SCK, MOSI, MISO, CSN y CE antes de energizar.
3. Se recomienda un condensador de 10 µF entre VCC y GND del módulo.
4. Alimentar la Pico por USB o batería externa.
5. Fijar `DEVICE_NAME = "PICO_A"` y `NODE_ID = 1` en un nodo, y `"PICO_B"` y `2` en el otro.

## Carga del firmware
1. Instalar MicroPython en cada Pico 2 W y abrir Thonny.
2. Copiar `nrf24l01.py` y el programa principal como `main.py`.
3. Reiniciar y esperar en consola: `nRF24L01 iniciado`, `BLE anunciando: PICO_x`, `SISTEMA INTEGRADO INICIADO`.

## Uso de la aplicación
1. Abrir App-Blu y buscar el nodo (`PICO_A` o `PICO_B`).
2. Conectar; en consola aparece `Telefono conectado por BLE`.
3. Escribir el texto y enviarlo: la Pico lo recibe por BLE, lo fragmenta y lo transmite por radio.
4. El otro nodo reensambla el mensaje y lo notifica a su dispositivo.
5. Con 20 B por notificación BLE y 11 B por fragmento RF, los mensajes largos se fragmentan automáticamente (máx. 2805 B).

## Portadora de prueba
El programa de portadora continua (canal 46, 0 dBm) se guarda como `main.py` y no usa `nrf24l01.py`. Se detiene desconectando la Pico o con Ctrl+C. Úsalo solo durante las mediciones y luego restaura el programa principal.

## Solución de problemas
| Síntoma | Causa / solución |
|---|---|
| `OSError: nRF24L01+ Hardware not responding` | La Pico no se comunica con el módulo: revisar soldaduras y continuidad de GND, VCC, MISO y CSN, o probar el módulo en otra Pico. |
| No aparece PICO_A ni PICO_B | Activar Bluetooth y permisos de dispositivos cercanos; verificar `BLE anunciando` en consola. |
| Hay conexión BLE pero no llegan mensajes | Confirmar mismo canal, velocidad (1 Mbps) y dirección en ambos nodos, y que cada dispositivo esté conectado a su nodo. |
| El texto llega partido o con `\x00` final | Cada escritura BLE admite 20 B con el MTU por defecto y algunas apps añaden un terminador nulo. |
