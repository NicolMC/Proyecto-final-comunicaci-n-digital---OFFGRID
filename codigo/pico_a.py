import bluetooth
import struct
import time
from micropython import const
from machine import Pin, SPI, ADC
from nrf24l01 import NRF24L01, POWER_0, POWER_1, POWER_2, POWER_3, SPEED_1M

# ==========================================
# 1. IDENTIDAD DEL NODO
# ==========================================

DEVICE_NAME = "PICO_A"   # Cambiar a "PICO_B" en la otra Pico
NODE_ID = 1              # Cambiar a 2 en PICO_B

# ==========================================
# 1b. BATERIA (divisor resistivo en GP26)
# ==========================================
# Bateria+ --[R1]--+--[R2]-- GND ; el punto medio va a GP26 (ADC0)
# Con R1 = R2 = 100k la relacion es 2.0 (4.2 V -> 2.1 V en el pin)

BATTERY_ENABLED = False   # False si todavia no cableaste el divisor
BAT_ADC_PIN = 26
DIVIDER_RATIO = 2.0      # (R1 + R2) / R2
VREF = 3.3
BAT_CAL = 1.0            # factor de calibracion: V_multimetro / V_reportada
BAT_UNKNOWN = 255        # valor que significa "no disponible"

# Curva aproximada de una LiPo de 1 celda (V, %). Es una ESTIMACION:
# varia con la temperatura, el envejecimiento y la carga (TX del radio).
LIPO_TABLE = (
    (4.20, 100), (4.10, 90), (4.00, 80), (3.90, 65), (3.80, 50),
    (3.70, 35), (3.60, 20), (3.50, 10), (3.30, 0),
)

bat_adc = ADC(Pin(BAT_ADC_PIN)) if BATTERY_ENABLED else None

# ==========================================
# 1c. PRUEBAS DE ALCANCE
# ==========================================

RANGE_TEST = True        # latidos rapidos (~4 Hz) para tener estadistica por posicion
TEST_POWER = POWER_3     # nominal: POWER_0 = -18, _1 = -12, _2 = -6, _3 = 0 dBm
REPORT_MS = 10000        # ventana de cada reporte de metricas (ms)

# Registros del nRF24L01+ (no definidos en el driver estandar)
OBSERVE_TX = const(0x08)   # bits 3:0 = ARC_CNT (reintentos del ultimo paquete)
RPD_REG = const(0x09)      # bit 0 = RPD (potencia recibida > -64 dBm)


def read_battery_voltage():
    total = 0
    for _ in range(16):
        total += bat_adc.read_u16()
    raw = total / 16
    return raw * VREF / 65535 * DIVIDER_RATIO * BAT_CAL


def battery_percent():
    if not BATTERY_ENABLED:
        return BAT_UNKNOWN
    v = read_battery_voltage()
    if v >= LIPO_TABLE[0][0]:
        return 100
    if v <= LIPO_TABLE[-1][0]:
        return 0
    for i in range(len(LIPO_TABLE) - 1):
        v1, p1 = LIPO_TABLE[i]
        v2, p2 = LIPO_TABLE[i + 1]
        if v2 <= v <= v1:
            return int(p2 + (p1 - p2) * (v - v2) / (v1 - v2))
    return 0


# ==========================================
# 2. CONFIGURACION BLUETOOTH BLE
# ==========================================

_IRQ_CENTRAL_CONNECT = const(1)
_IRQ_CENTRAL_DISCONNECT = const(2)
_IRQ_GATTS_WRITE = const(3)

_FLAG_NOTIFY = const(0x0010)
_FLAG_WRITE = const(0x0008)
_FLAG_WRITE_NO_RESPONSE = const(0x0004)

UART_UUID = bluetooth.UUID("6E400001-B5A3-F393-E0A9-E50E24DCCA9E")
UART_RX = bluetooth.UUID("6E400002-B5A3-F393-E0A9-E50E24DCCA9E")
UART_TX = bluetooth.UUID("6E400003-B5A3-F393-E0A9-E50E24DCCA9E")

ble = bluetooth.BLE()
ble.active(True)
ble.config(gap_name=DEVICE_NAME)

service = (
    UART_UUID,
    (
        (UART_TX, _FLAG_NOTIFY),
        (UART_RX, _FLAG_WRITE | _FLAG_WRITE_NO_RESPONSE),
    ),
)

handles = ble.gatts_register_services((service,))
tx_handle = handles[0][0]
rx_handle = handles[0][1]

# Buffer ampliado y en modo "append" para no perder escrituras
ble.gatts_set_buffer(rx_handle, 512, True)

conn_handle = None
advertising = False

pending_messages = []
MAX_PENDING = 20

# Reensamblado de mensajes del telefono: el texto termina en "\n"
# (App Inventor ademas puede anadir un \x00 al final de cada escritura)
rx_buffer = bytearray()
MAX_TEXT = 200


def advertising_payload(name):
    payload = bytearray()

    payload += struct.pack("BB", 2, 0x01)
    payload += b"\x06"

    name_bytes = name.encode()
    payload += struct.pack("BB", len(name_bytes) + 1, 0x09)
    payload += name_bytes

    uuid_bytes = bytes(UART_UUID)
    payload += struct.pack("BB", len(uuid_bytes) + 1, 0x07)
    payload += uuid_bytes

    return payload


adv_data = advertising_payload(DEVICE_NAME)


def ble_irq(event, data):
    global conn_handle, advertising, rx_buffer

    if event == _IRQ_CENTRAL_CONNECT:
        conn_handle, _, _ = data
        advertising = False
        print("Telefono conectado por BLE")

    elif event == _IRQ_CENTRAL_DISCONNECT:
        conn_handle = None
        advertising = False
        rx_buffer = bytearray()
        print("Telefono desconectado")

    elif event == _IRQ_GATTS_WRITE:
        _, handle = data

        if handle == rx_handle:
            value = ble.gatts_read(rx_handle)

            for b in value:
                if b == 10 or b == 0:          # "\n" o terminador nulo
                    if rx_buffer and len(pending_messages) < MAX_PENDING:
                        pending_messages.append(bytes(rx_buffer))
                    rx_buffer = bytearray()
                else:
                    rx_buffer.append(b)
                    if len(rx_buffer) >= MAX_TEXT:
                        # mensaje demasiado largo: se envia lo acumulado
                        if len(pending_messages) < MAX_PENDING:
                            pending_messages.append(bytes(rx_buffer))
                        rx_buffer = bytearray()


ble.irq(ble_irq)


def start_advertising():
    global advertising

    if conn_handle is None and not advertising:
        ble.gap_advertise(100000, adv_data=adv_data)
        advertising = True
        print("BLE anunciando:", DEVICE_NAME)


# ==========================================
# 3. CONFIGURACION NRF24L01
# ==========================================

spi = SPI(
    0,
    baudrate=4000000,
    polarity=0,
    phase=0,
    sck=Pin(18),
    mosi=Pin(19),
    miso=Pin(16)
)

cs = Pin(20, Pin.OUT, value=1)
ce = Pin(17, Pin.OUT, value=0)

ADDRESS = b"NODE1"
PAYLOAD_SIZE = 16

radio = NRF24L01(
    spi,
    cs,
    ce,
    channel=46,
    payload_size=PAYLOAD_SIZE
)

# POWER_3 y SPEED_1M deben ser iguales en las dos Pico.
radio.set_power_speed(TEST_POWER, SPEED_1M)

radio.open_tx_pipe(ADDRESS)
radio.open_rx_pipe(1, ADDRESS)
radio.start_listening()

print("nRF24L01 iniciado")
print("Nodo:", NODE_ID)
print("Canal RF: 46")

# ==========================================
# 4. VARIABLES DE MENSAJES Y ESTADO
# ==========================================

rx_state = {}
message_id = 0

# Cada paquete RF contiene:
# 5 bytes de encabezado + 11 bytes de mensaje
CHUNK_SIZE = 11
RX_TIMEOUT_MS = 3000   # descarta mensajes incompletos tras 3 s

# Mensajes entre Picos (primer byte = tipo):
#   b"M" + texto            -> chat
#   b"H" + BBB + T          -> latido: BBB = bateria (000-100, 255 = n/d),
#                              T = 1 si el telefono de ese nodo esta conectado,
#                              SSS = contador 000-255 (para contar perdidas)
HEARTBEAT_MS = (250 + NODE_ID * 40) if RANGE_TEST else (2000 + NODE_ID * 250)   # desfasado para que no choquen
PEER_TIMEOUT_MS = 7000                # sin latidos por 7 s = enlace caido
STATUS_MS = 2000                      # cada cuanto se informa al telefono

peer_last_seen = None
peer_batt = BAT_UNKNOWN
peer_phone = False
own_batt = battery_percent()
rf_fail = 0

# ==========================================
# 5. ENVIO DE MENSAJES POR RADIO
# ==========================================


def send_radio_message(message, quiet=False):

    global message_id, rf_fail

    message = bytes(message)

    if len(message) > 2805:
        message = message[:2805]

    message_id = (message_id + 1) % 256

    total = max(1, (len(message) + CHUNK_SIZE - 1) // CHUNK_SIZE)

    radio.stop_listening()

    try:
        for index in range(total):

            start = index * CHUNK_SIZE
            chunk = message[start:start + CHUNK_SIZE]

            last_length = len(chunk) if index == total - 1 else CHUNK_SIZE

            packet = bytes([
                NODE_ID,
                message_id,
                index,
                total,
                last_length
            ]) + chunk

            # Se rellena siempre hasta 16 bytes (payload estatico)
            packet += b"\x00" * (PAYLOAD_SIZE - len(packet))

            radio.send(packet)

            time.sleep_ms(10)

        if not quiet:
            print("Mensaje enviado por RF")

    except OSError as error:
        rf_fail += 1
        print("Error RF:", error, "| fallos acumulados:", rf_fail)

    finally:
        radio.start_listening()


def send_heartbeat():
    phone = 1 if conn_handle is not None else 0
    msg = "H%03d%d" % (own_batt, phone)
    send_radio_message(msg.encode(), quiet=True)


# ==========================================
# 6. RECEPCION Y RECONSTRUCCION RF
# ==========================================


def link_up():
    if peer_last_seen is None:
        return False
    return time.ticks_diff(time.ticks_ms(), peer_last_seen) < PEER_TIMEOUT_MS


def handle_remote(message):
    global peer_last_seen, peer_batt, peer_phone

    kind = message[:1]

    if kind == b"M":
        text = message[1:]
        print("Mensaje recibido por RF:", text)
        notify_phone(b"M|" + text + b"\n")

    elif kind == b"H":
        try:
            peer_batt = int(message[1:4].decode())
            peer_phone = (message[4:5] == b"1")
            peer_last_seen = time.ticks_ms()
        except ValueError:
            pass


def receive_radio_message():

    # Limpieza de mensajes incompletos que nunca terminaron de llegar
    now = time.ticks_ms()
    for k in list(rx_state.keys()):
        if time.ticks_diff(now, rx_state[k]["t"]) > RX_TIMEOUT_MS:
            del rx_state[k]

    while radio.any():

        packet = radio.recv()

        if len(packet) < 5:
            continue

        sender = packet[0]
        msg_id = packet[1]
        index = packet[2]
        total = packet[3]
        last_length = packet[4]

        if sender not in (1, 2) or sender == NODE_ID:
            continue

        if total == 0 or index >= total:
            continue

        if last_length > CHUNK_SIZE:
            continue

        key = sender

        if key not in rx_state or rx_state[key]["id"] != msg_id:
            rx_state[key] = {
                "id": msg_id,
                "total": total,
                "parts": {},
                "last": last_length,
                "t": time.ticks_ms()
            }

        state = rx_state[key]

        if state["total"] != total:
            continue

        state["parts"][index] = packet[5:5 + CHUNK_SIZE]
        state["t"] = time.ticks_ms()

        if index == total - 1:
            state["last"] = last_length

        if len(state["parts"]) == total:

            message = b"".join(state["parts"][i] for i in range(total))

            message = message[:((total - 1) * CHUNK_SIZE) + state["last"]]

            del rx_state[key]

            handle_remote(message)


# ==========================================
# 7. NOTIFICACIONES BLUETOOTH
# ==========================================


def split_utf8(data, size=20):
    # Parte en bloques de hasta 'size' bytes sin cortar caracteres UTF-8
    # (para no danar tildes y "ñ" entre notificaciones)
    chunks = []
    i = 0
    while i < len(data):
        end = min(i + size, len(data))
        while end < len(data) and end > i + 1 and (data[end] & 0xC0) == 0x80:
            end -= 1
        chunks.append(data[i:end])
        i = end
    return chunks


def notify_phone(message, quiet=False):

    if conn_handle is None:
        if not quiet:
            print("Mensaje recibido, pero no hay telefono conectado")
        return

    try:
        for chunk in split_utf8(message):
            ble.gatts_notify(conn_handle, tx_handle, chunk)
            time.sleep_ms(30)

        if not quiet:
            print("Mensaje enviado al telefono por BLE")

    except OSError as error:
        print("Error notificando por BLE:", error)


def send_status():
    # S|enlace|telefono_remoto|bateria_propia|bateria_remota
    up = link_up()
    line = "S|%d|%d|%d|%d\n" % (
        1 if up else 0,
        1 if (up and peer_phone) else 0,
        own_batt,
        peer_batt if up else BAT_UNKNOWN,
    )
    notify_phone(line.encode(), quiet=True)


# ==========================================
# 8. PROGRAMA PRINCIPAL
# ==========================================

print("SISTEMA INTEGRADO INICIADO")

start_advertising()

t0 = time.ticks_ms()
last_hb = t0
last_status = t0
last_bat = t0

while True:

    start_advertising()

    now = time.ticks_ms()

    # Bateria propia cada 5 s
    if time.ticks_diff(now, last_bat) >= 5000:
        own_batt = battery_percent()
        last_bat = now

    # Mensajes del telefono pendientes -> RF (tipo "M")
    if pending_messages:
        text = pending_messages.pop(0)
        print("Mensaje recibido por BLE:", text)
        send_radio_message(b"M" + text)

    # Mensajes que llegaron por RF
    receive_radio_message()

    # Latido hacia el otro nodo
    if time.ticks_diff(now, last_hb) >= HEARTBEAT_MS:
        send_heartbeat()
        last_hb = now

    # Estado hacia el telefono
    if time.ticks_diff(now, last_status) >= STATUS_MS:
        send_status()
        last_status = now

    time.sleep_ms(5)
