<div align="center">

# 📡 OFFGRID

### Mensajería de texto sin Internet, sin datos móviles y sin Wi-Fi

Puente **Bluetooth Low Energy ↔ nRF24L01+** con dos **Raspberry Pi Pico 2 W**:
escribe en tu teléfono, el mensaje viaja por radio de 2,4 GHz y aparece en el teléfono de la otra persona.

![MicroPython](https://img.shields.io/badge/MicroPython-Pico%202%20W-2b5b84?logo=micropython&logoColor=white)
![BLE](https://img.shields.io/badge/Bluetooth-Low%20Energy-0082FC?logo=bluetooth&logoColor=white)
![Radio](https://img.shields.io/badge/Radio-nRF24L01%2B%202.4%20GHz-orange)
![Estado](https://img.shields.io/badge/estado-prototipo%20funcional-green)
![Licencia](https://img.shields.io/badge/licencia-MIT-lightgrey)

<img src="docs/images/04_prototipo_exterior.png" alt="Prototipo OFFGRID" width="320">

</div>

---

## 🎯 ¿Qué es OFFGRID?

OFFGRID es un sistema de comunicación para **zonas sin cobertura celular ni Wi-Fi** (senderismo, fincas, eventos, zonas de obra). El usuario no necesita saber nada técnico: se conecta con su teléfono por Bluetooth a un pequeño dispositivo de bajo costo y escribe.

| Problema | Solución OFFGRID |
|---|---|
| Sin red celular ni Wi-Fi no hay mensajería | Enlace de radio directo entre dos nodos |
| El usuario ya tiene un teléfono | Interfaz por **BLE** y app tipo chat (**App-Blu**) |
| Los dispositivos de comunicación son caros | Hardware de bajo costo y bajo consumo (Pico 2 W + nRF24L01+) |

## 🧭 Arquitectura

```mermaid
flowchart LR
    TA["📱 Teléfono A<br/>App-Blu"] -- BLE --> PA["Pico 2 W<br/>PICO_A"]
    PA -- SPI --> RA["nRF24L01+ (A)"]
    RA -. "2446 MHz · canal 46 · 1 Mbps" .-> RB["nRF24L01+ (B)"]
    RB -- SPI --> PB["Pico 2 W<br/>PICO_B"]
    PB -- BLE --> TB["📱 Teléfono B<br/>App-Blu"]
```

**Flujo de un mensaje**

1. App-Blu escribe el texto por BLE (servicio tipo *Nordic UART*).
2. La Pico lo divide en fragmentos de **11 B** con cabecera de **5 B** (paquete fijo de 16 B).
3. El nRF24L01+ lo transmite por radio al otro nodo.
4. El nodo remoto **reensambla** el mensaje y lo notifica por BLE en bloques de 20 B.
5. App-Blu lo muestra en el chat.

> Mensaje máximo: **2805 B** (255 fragmentos × 11 B). Los mensajes incompletos se descartan tras 3 s.

<p align="center">
  <img src="docs/images/01_diagrama_hardware.png" alt="Diagrama de hardware" width="48%">
  <img src="docs/images/02_diagrama_software.png" alt="Diagrama de software" width="48%">
</p>

## ✨ Características

- 🔗 **Doble enlace**: BLE hacia el teléfono, nRF24L01+ (GFSK, 2,4 GHz) entre nodos.
- 🧩 **Fragmentación y reensamblado** automático de mensajes largos.
- 📲 **App móvil propia** (App-Blu, MIT App Inventor) con mensajes de chat e indicadores de estado/batería.
- 🔋 **Bajo costo y bajo consumo**, alimentable por USB o batería externa.
- 🔬 **Caracterizado experimentalmente**: sniffer BLE, analizador lógico SPI, analizador de espectro y medición de potencia vs. distancia.

## 🔧 Hardware

| Componente | Cantidad | Función |
|---|:---:|---|
| Raspberry Pi Pico 2 W | 2 | Microcontrolador + BLE |
| Módulo nRF24L01+ | 2 | Transceptor de 2,4 GHz |
| Condensador 10 µF | 2 | Desacople entre VCC y GND del módulo |
| Caja, interruptor, antena, batería/USB | 2 | Encapsulado y alimentación |
| Teléfono o iPad con BLE | 2 | Interfaz de usuario |

### Conexiones (SPI0, 4 MHz, modo 0)

| Señal | Pin Pico | Pin nRF24L01+ |
|---|---|---|
| SCK | GP18 | SCK |
| MOSI | GP19 | MOSI |
| MISO | GP16 | MISO |
| CSN | GP20 | CSN |
| CE | GP17 | CE |
| VCC | 3V3(OUT) pin 36 | VCC (**nunca a 5 V**) |
| GND | GND | GND |

<p align="center">
  <img src="docs/images/03_esquematico_conexion.png" alt="Esquemático" width="55%">
  <img src="docs/images/05_prototipo_interior.png" alt="Interior del prototipo" width="40%">
</p>

## 📦 Protocolo de radio

Canal **46 (2446 MHz)**, **1 Mbps**, **0 dBm**, dirección `b"NODE1"`, payload fijo de **16 B**.

| Byte | Campo | Contenido |
|:---:|---|---|
| 0 | `NODE_ID` | Emisor (1 o 2) |
| 1 | `message_id` | Identificador del mensaje (0–255) |
| 2 | `índice` | Número de fragmento |
| 3 | `total` | Fragmentos del mensaje |
| 4 | `longitud` | Bytes útiles del último fragmento |
| 5–15 | `datos` | 11 B (relleno con `0x00`) |

Eficiencia máxima de datos de aplicación dentro del payload: 11/16 = **68,75 %**.

## 📊 Resultados experimentales

| Prueba | Herramienta | Resultado |
|---|---|---|
| Tráfico BLE | nRF52840 sniffer + Wireshark | Anuncio, `CONNECT_IND`, escrituras y notificaciones ATT/GATT en ambos nodos |
| Bus SPI | Analizador lógico + Logic 2 | Transacción de 2 bytes consistente con lectura de `FIFO_STATUS`; `f_SCK ≈ 4 MHz` |
| Espectro 2,4 GHz | Anritsu MS2724B | Actividad con/sin transmisión; pico cercano a 2,446 GHz |
| Potencia vs. distancia | Dongle nRF52 + RSSI Viewer | Exponente de pérdida **n ≈ 2,42** (R² ≈ 0,94) |
| Potencia a 40 m | Portadora continua 0 dBm | ≈ **−83,5 dBm** (sensibilidad del nRF24L01+ a 1 Mbps: −85 dBm) |

<p align="center">
  <img src="docs/images/16_potencia_vs_distancia.png" alt="Potencia recibida vs distancia" width="80%"><br>
  <em>Potencia recibida a 2446 MHz: ajuste log-distancia vs. espacio libre. Datos en <a href="data/potencia_vs_distancia.csv">data/potencia_vs_distancia.csv</a>.</em>
</p>

<details>
<summary><b>📡 Espectro de 2,4 GHz (referencia vs. transmisión)</b></summary>
<p align="center">
  <img src="docs/images/14_espectro_referencia.png" alt="Espectro referencia" width="48%">
  <img src="docs/images/15_espectro_transmision.png" alt="Espectro durante transmisión" width="48%">
</p>
</details>

<details>
<summary><b>🔍 Capturas BLE y SPI</b></summary>
<p align="center">
  <img src="docs/images/07_ble_anuncio_pico_a.png" alt="Anuncio BLE" width="48%">
  <img src="docs/images/08_ble_connect_ind.png" alt="CONNECT_IND" width="48%">
  <img src="docs/images/09_ble_write_commands.png" alt="Write Commands" width="48%">
  <img src="docs/images/12_ble_notificacion_pico_b.png" alt="Notificación PICO_B" width="48%">
  <img src="docs/images/13_spi_logic2.png" alt="Captura SPI en Logic 2" width="96%">
</p>
</details>

<details>
<summary><b>📱 Aplicación App-Blu</b></summary>
<p align="center">
  <img src="docs/images/11_app_blu_ipad.png" alt="App-Blu en iPad" width="60%">
  <img src="docs/images/10_app_inventor_bloques.png" alt="Bloques de MIT App Inventor" width="30%">
</p>
</details>

### Modelo de propagación

Modelo log-distancia: `Pr(d) = P₀ − 10·n·log₁₀(d/d₀)`, con `d₀ = 1 m`, `P₀ = −44,4 dBm` y `n = 2,42`.

## 🚀 Inicio rápido

1. **Montaje**: conecta cada nRF24L01+ a su Pico según la tabla de conexiones y añade el condensador de 10 µF.
2. **Firmware**: instala MicroPython en cada Pico 2 W, copia `nrf24l01.py` y `main.py` (Thonny) y define `DEVICE_NAME`/`NODE_ID` (`PICO_A`/1 y `PICO_B`/2).
3. **Verifica en consola**: `nRF24L01 iniciado` → `BLE anunciando: PICO_x` → `SISTEMA INTEGRADO INICIADO`.
4. **App**: abre App-Blu, busca `PICO_A` o `PICO_B`, conecta y escribe.

Manual completo y solución de problemas: [`docs/MANUAL.md`](docs/MANUAL.md).

## 📁 Estructura del repositorio

```
OFFGRID/
├── README.md
├── LICENSE
├── codigo/                     # Firmware, pruebas y app (ver codigo/README.md)
├── data/
│   └── potencia_vs_distancia.csv
└── docs/
    ├── Informe_proyecto_Final_OFFGRID.pdf   # Informe técnico completo (IEEE)
    ├── MANUAL.md                            # Manual de funcionamiento
    └── images/                              # Diagramas, capturas y fotos
```

## ⚠️ Estado y limitaciones

Este es un **prototipo académico**. Para ser transparentes con lo que está y no está validado:

- ✅ Validado: enlace BLE teléfono ↔ nodo (ambos sentidos), bus SPI, espectro y potencia recibida vs. distancia.
- ⏳ Pendiente: caracterizar el tráfico del enlace nRF24L01+ entre nodos y medir la **tasa de entrega de paquetes (PDR)**.
- El alcance de ~47 m es una **extrapolación del modelo**, no un alcance demostrado.
- No es un sistema de emergencia certificado.

**Trabajo futuro**: prueba de alcance (20 mensajes por distancia, criterio PDR ≥ 90 %), medición de latencia y pérdidas, uso de ACK/retransmisiones de Enhanced ShockBurst, y mayor MTU BLE.

## 👥 Equipo

Programa de Ingeniería en Telecomunicaciones, **Universidad Militar Nueva Granada** (Bogotá, Colombia).

| Integrante | Aportes principales |
|---|---|
| **Nicol Martínez Cruz** | Firmware MicroPython, capturas BLE (sniffer/Wireshark), análisis SPI y espectro |
| **Juan Pablo Correa Niño** | App App-Blu, firmware, medición de potencia vs. distancia, ajuste del modelo |
| **Juan David Acosta** | Design Thinking, diagramas, esquemático, manual, referencias e informe |

## 📚 Referencias principales

- Nordic Semiconductor, *nRF24L01+ Product Specification v1.0*.
- Bluetooth SIG, *Bluetooth Core Specification 5.4*.
- Nordic Semiconductor, *Nordic UART Service (NUS)*.
- T. S. Rappaport, *Wireless Communications: Principles and Practice*, 2.ª ed.
- Lista completa en el [informe](docs/Informe_proyecto_Final_OFFGRID.pdf).

## 📄 Licencia

Distribuido bajo licencia MIT. Consulta [`LICENSE`](LICENSE).
