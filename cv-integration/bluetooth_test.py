
import serial
import time

ports = ["COM4", "COM5", "COM8", "COM9"]

for port in ports:
    print(f"\nTesting {port}...")

    try:
        bt = serial.Serial(port, 115200, timeout=2)
        time.sleep(1)

        bt.write(b"HELLO_AEGIS\n")
        response = bt.read(12)

        print("Opened successfully.")
        print("Response:", repr(response))

        bt.close()

    except Exception as e:
        print("Failed:", e)
