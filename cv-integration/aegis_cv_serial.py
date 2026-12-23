
import cv2
import serial
import time
from ultralytics import YOLO

# USB communication
esp32 = serial.Serial()
esp32.port = "COM7"
esp32.baudrate = 115200
esp32.timeout = 0.1
esp32.dtr = False
esp32.rts = False
esp32.open()

time.sleep(2)
esp32.reset_input_buffer()

print("AEGIS USB connected.")

# Load YOLO model
model = YOLO("yolo26n.pt")

# Open webcam
camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("Camera unavailable.")
    esp32.close()
    raise SystemExit

print("Person detection active. Press Q to quit.")

last_result = None
last_sent = 0

while True:
    success, frame = camera.read()

    if not success:
        print("Camera frame unavailable.")
        break

    results = model(frame, verbose=False)

    person_detected = False

    for result in results:
        for box in result.boxes:
            if int(box.cls[0]) == 0 and float(box.conf[0]) >= 0.50:
                person_detected = True

                x1, y1, x2, y2 = map(int, box.xyxy[0])
                cv2.rectangle(frame, (x1, y1), (x2, y2),
                              (0, 255, 0), 2)

                cv2.putText(frame, "PERSON DETECTED",
                            (x1, y1 - 10),
                            cv2.FONT_HERSHEY_SIMPLEX,
                            0.7, (0, 255, 0), 2)

    current_result = (
        "PERSON_DETECTED" if person_detected
        else "NO_PERSON"
    )

    # Send only when detection status changes
    if current_result != last_result and time.time() - last_sent > 0.5:
        esp32.write((current_result + "\n").encode())
        print("Sent to ESP32:", current_result)

        last_result = current_result
        last_sent = time.time()

    cv2.imshow("AEGIS - Person Detection", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

camera.release()
cv2.destroyAllWindows()
esp32.close()
