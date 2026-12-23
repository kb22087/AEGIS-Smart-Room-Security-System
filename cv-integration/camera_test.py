
import cv2

print("AEGIS CAMERA TEST STARTING")

# Open default laptop webcam
camera = cv2.VideoCapture(0)

if not camera.isOpened():
    print("ERROR: Webcam could not be opened.")
    exit()

print("WEBCAM CONNECTED SUCCESSFULLY")
print("Press Q to close the camera window.")

while True:
    success, frame = camera.read()

    if not success:
        print("ERROR: Failed to capture frame.")
        break

    cv2.imshow("AEGIS - Live Camera Feed", frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

camera.release()
cv2.destroyAllWindows()

print("CAMERA TEST COMPLETED")
