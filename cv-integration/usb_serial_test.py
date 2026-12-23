
import serial
import time

PORT = "COM7"
BAUD = 115200

try:
    esp32 = serial.Serial()
    esp32.port = PORT
    esp32.baudrate = BAUD
    esp32.timeout = 3

    # Prevent automatic reset on connection
    esp32.dtr = False
    esp32.rts = False

    esp32.open()
    time.sleep(2)
    esp32.reset_input_buffer()

    print("Connected to AEGIS through USB!")

    esp32.write(b"HELLO_AEGIS\n")
    print("Message sent.")

    response = esp32.readline().decode(errors="replace").strip()
    print("ESP32 response:", response)

    esp32.close()

except serial.SerialException as error:
    print("Connection error:", error)
