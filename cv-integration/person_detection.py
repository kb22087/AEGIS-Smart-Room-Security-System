
import cv2
from ultralytics import YOLO

print("================================")
print(" AEGIS PERSON DETECTION SYSTEM")
print("================================")

# Load pretrained YOLO26 nano model
print("[1] Loading YOLO26n model...")

model = YOLO("yolo26n.pt")

print("[SUCCESS] Model loaded!")

# Open laptop webcam
print("[2] Opening webcam...")

camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("[ERROR] Webcam unavailable.")
    exit()

print("[SUCCESS] Webcam connected!")
print("[3] Person detection started.")
print("Press Q to exit.")

while True:

    success, frame = camera.read()

    if not success:
        print("[ERROR] Frame capture failed.")
        break

    # Run object detection
    results = model(frame, verbose=False)

    person_count = 0

    for result in results:

        for box in result.boxes:

            class_id = int(box.cls[0])
            confidence = float(box.conf[0])

            # COCO class 0 = person
            if class_id == 0 and confidence >= 0.50:

                person_count += 1

                x1, y1, x2, y2 = map(
                    int, box.xyxy[0]
                )

                # Draw bounding box
                cv2.rectangle(
                    frame,
                    (x1, y1),
                    (x2, y2),
                    (0, 255, 0),
                    2
                )

                cv2.putText(
                    frame,
                    f"PERSON {confidence:.2f}",
                    (x1, max(y1 - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2
                )

    # Display detection status
    if person_count > 0:
        status = f"PERSON DETECTED: {person_count}"
        color = (0, 255, 0)
    else:
        status = "NO PERSON DETECTED"
        color = (0, 0, 255)

    cv2.putText(
        frame,
        status,
        (15, 35),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        color,
        2
    )

    cv2.imshow("AEGIS - Person Detection", frame)

    if person_count > 0:
        print(f"[DETECTION] {person_count} person(s) detected.")

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

camera.release()
cv2.destroyAllWindows()

print("[SYSTEM] Person detection stopped.")
