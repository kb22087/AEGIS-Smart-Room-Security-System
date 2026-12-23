
import cv2
import serial
import time
import threading
from pathlib import Path
from ultralytics import YOLO


# ============================================================
# 1. CONFIGURATION
# ============================================================

MODEL_PATH = "yolo26n.pt"

SERIAL_PORT = "COM7"
BAUD_RATE = 115200

CAMERA_INDEX = 0

PERSON_CLASS_ID = 0
CONFIDENCE_THRESHOLD = 0.50

VERIFICATION_WINDOW = 5.0
REQUIRED_DETECTIONS = 3

HEARTBEAT_INTERVAL = 2.0
CAMERA_RETRY_INTERVAL = 2.0

DISPLAY_WINDOW = True


# ============================================================
# 2. SHARED STATE
# ============================================================

esp32 = None
camera = None

shutdown_event = threading.Event()
serial_lock = threading.Lock()

camera_healthy = threading.Event()
camera_healthy.set()

last_successful_frame = time.monotonic()

active_event_id = None
verification_start = 0.0
positive_detections = 0


# ============================================================
# 3. LOGGING
# ============================================================

def log(message):

    timestamp = time.strftime("%H:%M:%S")

    print(f"[{timestamp}] {message}", flush=True)


# ============================================================
# 4. SERIAL TRANSMISSION
# ============================================================

def send_to_esp32(message):

    global esp32

    try:

        with serial_lock:

            if esp32 is None or not esp32.is_open:
                return False

            esp32.write((message + "\n").encode("utf-8"))
            esp32.flush()

        log(f"[TX] {message}")

        return True

    except Exception as error:

        log(f"[SERIAL ERROR] {error}")

        return False


# ============================================================
# 5. INDEPENDENT HEARTBEAT THREAD
# ============================================================

def heartbeat_worker():

    while not shutdown_event.is_set():

        # Heartbeat is independent of YOLO inference and
        # individual frame capture failures.
        send_to_esp32("HEARTBEAT")

        shutdown_event.wait(HEARTBEAT_INTERVAL)


# ============================================================
# 6. SERIAL RECEIVER
# ============================================================

def serial_receiver():

    global active_event_id
    global verification_start
    global positive_detections

    while not shutdown_event.is_set():

        try:

            if esp32 is None or not esp32.is_open:
                time.sleep(0.1)
                continue

            if esp32.in_waiting > 0:

                with serial_lock:
                    incoming = esp32.readline().decode(
                        "utf-8",
                        errors="ignore"
                    ).strip()

                if not incoming:
                    continue

                log(f"[RX] {incoming}")

                if incoming.startswith("VERIFY,"):

                    parts = incoming.split(",")

                    if len(parts) == 2:

                        event_id = parts[1].strip()

                        active_event_id = event_id
                        verification_start = time.monotonic()
                        positive_detections = 0

                        log(
                            f"[VERIFY] Started event {event_id}"
                        )

            else:

                time.sleep(0.005)

        except Exception as error:

            log(f"[SERIAL RECEIVE ERROR] {error}")
            time.sleep(0.1)


# ============================================================
# 7. YOLO PERSON DETECTION
# ============================================================

def detect_person(model, frame):

    results = model.predict(
        source=frame,
        classes=[PERSON_CLASS_ID],
        conf=CONFIDENCE_THRESHOLD,
        verbose=False
    )

    for result in results:

        if result.boxes is not None:

            if len(result.boxes) > 0:
                return True

    return False


# ============================================================
# 8. CAMERA INITIALISATION
# ============================================================

def open_camera():

    global camera

    if camera is not None:
        camera.release()

    camera = cv2.VideoCapture(CAMERA_INDEX)

    if not camera.isOpened():

        log("[CAMERA] Unable to open webcam.")

        camera_healthy.clear()

        return False

    log("[CAMERA] Webcam opened successfully.")

    camera_healthy.set()

    return True


# ============================================================
# 9. VERIFICATION ENGINE
# ============================================================

def process_verification(person_detected):

    global active_event_id
    global positive_detections
    global verification_start

    if active_event_id is None:
        return

    if person_detected:

        positive_detections += 1

        log(
            f"[DETECTION] Positive "
            f"{positive_detections}/{REQUIRED_DETECTIONS}"
        )

    elapsed = time.monotonic() - verification_start

    if positive_detections >= REQUIRED_DETECTIONS:

        event_id = active_event_id

        log(
            f"[VERIFY] PERSON CONFIRMED: {event_id}"
        )

        send_to_esp32(
            f"RESULT,{event_id},PERSON_DETECTED"
        )

        active_event_id = None
        positive_detections = 0

    elif elapsed >= VERIFICATION_WINDOW:

        event_id = active_event_id

        log(
            f"[VERIFY] NO PERSON CONFIRMED: {event_id}"
        )

        send_to_esp32(
            f"RESULT,{event_id},NO_PERSON"
        )

        active_event_id = None
        positive_detections = 0


# ============================================================
# 10. MAIN PROGRAM
# ============================================================

def main():

    global esp32
    global camera
    global last_successful_frame

    try:

        # ----------------------------------------------------
        # LOAD MODEL
        # ----------------------------------------------------

        log("[MODEL] Loading YOLO model...")

        model_path = (
            Path(__file__).resolve().parent / MODEL_PATH
        )

        if not model_path.exists():

            raise FileNotFoundError(
                f"Model not found: {model_path}"
            )

        model = YOLO(str(model_path))

        log("[MODEL] YOLO model loaded successfully.")

        # ----------------------------------------------------
        # CONNECT ESP32
        # ----------------------------------------------------

        log(f"[SERIAL] Connecting to {SERIAL_PORT}...")

        esp32 = serial.Serial(
            port=SERIAL_PORT,
            baudrate=BAUD_RATE,
            timeout=0.1,
            write_timeout=1
        )

        time.sleep(2)

        log("[SERIAL] ESP32 connected.")

        # ----------------------------------------------------
        # OPEN CAMERA
        # ----------------------------------------------------

        log("[CAMERA] Initialising webcam...")

        if not open_camera():

            raise RuntimeError(
                "Webcam could not be opened."
            )

        last_successful_frame = time.monotonic()

        # ----------------------------------------------------
        # START HEARTBEAT
        # ----------------------------------------------------

        heartbeat_thread = threading.Thread(
            target=heartbeat_worker,
            daemon=True
        )

        heartbeat_thread.start()

        # ----------------------------------------------------
        # START SERIAL RECEIVER
        # ----------------------------------------------------

        receiver_thread = threading.Thread(
            target=serial_receiver,
            daemon=True
        )

        receiver_thread.start()

        log("[AEGIS] CV verification system online.")

        # ----------------------------------------------------
        # MAIN CV LOOP
        # ----------------------------------------------------

        last_camera_retry = 0.0

        while not shutdown_event.is_set():

            # -----------------------------------------------
            # CAMERA RECOVERY
            # -----------------------------------------------

            if camera is None or not camera.isOpened():

                camera_healthy.clear()

                if (
                    time.monotonic() - last_camera_retry
                    >= CAMERA_RETRY_INTERVAL
                ):

                    last_camera_retry = time.monotonic()

                    log("[CAMERA] Attempting reconnection...")

                    if open_camera():

                        last_successful_frame = time.monotonic()

                time.sleep(0.05)

                continue

            # -----------------------------------------------
            # CAPTURE FRAME
            # -----------------------------------------------

            ret, frame = camera.read()

            if not ret:

                log("[CAMERA ERROR] Frame capture failed.")

                camera_healthy.clear()

                if active_event_id is not None:

                    event_id = active_event_id

                    send_to_esp32(
                        f"RESULT,{event_id},CAMERA_ERROR"
                    )

                    active_event_id = None

                    log(
                        "[VERIFY] Camera failure reported "
                        "to ESP32."
                    )

                camera.release()
                camera = None

                continue

            last_successful_frame = time.monotonic()
            camera_healthy.set()

            # -----------------------------------------------
            # YOLO INFERENCE
            # -----------------------------------------------

            try:

                person_detected = detect_person(
                    model,
                    frame
                )

            except Exception as error:

                log(f"[YOLO ERROR] {error}")

                camera_healthy.clear()

                if active_event_id is not None:

                    event_id = active_event_id

                    send_to_esp32(
                        f"RESULT,{event_id},CAMERA_ERROR"
                    )

                    active_event_id = None

                continue

            # -----------------------------------------------
            # VERIFY PIR EVENT
            # -----------------------------------------------

            process_verification(person_detected)

            # -----------------------------------------------
            # DISPLAY
            # -----------------------------------------------

            if DISPLAY_WINDOW:

                display_frame = frame.copy()

                status = (
                    "PERSON DETECTED"
                    if person_detected
                    else "NO PERSON"
                )

                colour = (
                    (0, 255, 0)
                    if person_detected
                    else (0, 0, 255)
                )

                cv2.putText(
                    display_frame,
                    status,
                    (20, 35),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    colour,
                    2
                )

                cv2.imshow(
                    "AEGIS - Person Detection",
                    display_frame
                )

                if cv2.waitKey(1) & 0xFF == ord("q"):
                    break

    except KeyboardInterrupt:

        log("[AEGIS] Shutdown requested.")

    except Exception as error:

        log(f"[FATAL ERROR] {error}")

    finally:

        shutdown_event.set()

        if camera is not None:
            camera.release()

        cv2.destroyAllWindows()

        if esp32 is not None and esp32.is_open:
            esp32.close()

        log("[AEGIS] CV system stopped.")


# ============================================================
# 11. ENTRY POINT
# ============================================================

if __name__ == "__main__":
    main()
