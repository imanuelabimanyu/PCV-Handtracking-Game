import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision


class HandTracker:
    def __init__(self, model_path="hand_landmarker.task", max_hands=1, detection_con=0.7, track_con=0.7):
        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=max_hands,
            min_hand_detection_confidence=detection_con,
            min_tracking_confidence=track_con
        )
        self.detector = vision.HandLandmarker.create_from_options(options)
        self.results = None
        self.tip_ids = [4, 8, 12, 16, 20]
        self.connections = [
            (0, 1), (1, 2), (2, 3), (3, 4),        # Ibu jari
            (0, 5), (5, 6), (6, 7), (7, 8),        # Telunjuk
            (5, 9), (9, 10), (10, 11), (11, 12),   # Jari tengah
            (9, 13), (13, 14), (14, 15), (15, 16), # Jari manis
            (13, 17), (17, 18), (18, 19), (19, 20),# Kelingking
            (0, 17)                                # Telapak
        ]

    def find_hands(self, img, timestamp_ms, draw=True):
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=img_rgb)
        self.results = self.detector.detect_for_video(mp_image, timestamp_ms)

        if self.results.hand_landmarks and draw:
            h, w, _ = img.shape
            for hand_lms in self.results.hand_landmarks:
                points = [(int(lm.x * w), int(lm.y * h)) for lm in hand_lms]
                for start_idx, end_idx in self.connections:
                    cv2.line(img, points[start_idx], points[end_idx], (255, 255, 255), 2)
                for cx, cy in points:
                    cv2.circle(img, (cx, cy), 4, (0, 0, 255), cv2.FILLED)
        return img

    def get_landmarks(self, img, hand_no=0):
        lm_list = []
        if self.results and self.results.hand_landmarks:
            if hand_no < len(self.results.hand_landmarks):
                my_hand = self.results.hand_landmarks[hand_no]
                h, w, _ = img.shape
                for idx, lm in enumerate(my_hand):
                    cx, cy = int(lm.x * w), int(lm.y * h)
                    lm_list.append([idx, cx, cy])
        return lm_list

    def get_hand_facing(self, lm_list, hand_no=0):
        """
        Mendeteksi apakah tangan menghadap depan ('PALM' / telapak)
        atau membelakangi kamera ('BACK' / punggung tangan) pada gambar yang sudah di-flip.
        """
        if not lm_list or not self.results or not self.results.handedness:
            return "UNKNOWN"

        if hand_no >= len(self.results.handedness):
            return "UNKNOWN"

        # Karena gambar sudah di-flip (mirror), MediaPipe melabeli tangan kanan user sebagai 'Left'
        hand_label = self.results.handedness[hand_no][0].category_name

        # Bandingkan koordinat X pangkal telunjuk (ID 5) vs pangkal kelingking (ID 17)
        x_index_mcp = lm_list[5][1]
        x_pinky_mcp = lm_list[17][1]

        if hand_label == "Right":
            return "PALM" if x_index_mcp > x_pinky_mcp else "BACK"
        else:
            return "PALM" if x_index_mcp < x_pinky_mcp else "BACK"

    def fingers_up(self, lm_list, hand_no=0):
        if not lm_list:
            return []

        fingers = []
        facing = self.get_hand_facing(lm_list, hand_no)
        hand_label = "Right"
        if self.results and self.results.handedness and hand_no < len(self.results.handedness):
            hand_label = self.results.handedness[hand_no][0].category_name

        # Deteksi ibu jari disesuaikan dengan handedness gambar mirror dan palm/back
        thumb_tip_x = lm_list[self.tip_ids[0]][1]
        thumb_ip_x = lm_list[self.tip_ids[0] - 1][1]

        if (hand_label == "Right" and facing == "BACK") or (hand_label == "Left" and facing == "PALM"):
            fingers.append(1 if thumb_tip_x < thumb_ip_x else 0)
        else:
            fingers.append(1 if thumb_tip_x > thumb_ip_x else 0)

        # 4 jari lainnya (cek sumbu Y)
        for idx in range(1, 5):
            if lm_list[self.tip_ids[idx]][2] < lm_list[self.tip_ids[idx] - 2][2]:
                fingers.append(1)
            else:
                fingers.append(0)

        return fingers


def find_working_camera():
    """Mencari indeks kamera yang aktif menggunakan DirectShow (Windows)."""
    for idx in range(3):
        cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret and frame is not None and frame.size > 0:
                print(f"Kamera ditemukan pada indeks {idx} ({frame.shape[1]}x{frame.shape[0]})")
                return cap
        cap.release()
    return None

def main():
    cap = find_working_camera()
    if cap is None:
        print("ERROR: Kamera tidak ditemukan!")
        return

    tracker = HandTracker(model_path="hand_landmarker.task", max_hands=1)
    timestamp_ms = 0
    window_name = "Hand Tracking Standalone Demo"

    while True:
        success, img = cap.read()
        if not success or img is None:
            continue

        img = cv2.flip(img, 1)
        timestamp_ms += 33

        img = tracker.find_hands(img, timestamp_ms, draw=True)
        lm_list = tracker.get_landmarks(img)

        if len(lm_list) != 0:
            # Titik tengah telapak tangan (ID 9) sebagai acuan posisi pesawat
            cx, cy = lm_list[9][1], lm_list[9][2]
            cv2.circle(img, (cx, cy), 12, (0, 255, 0), cv2.FILLED)

            facing = tracker.get_hand_facing(lm_list)
            fingers = tracker.fingers_up(lm_list)
            total_fingers = fingers.count(1)

            if facing == "BACK":
                status_aksi = "PUNGGUNG TANGAN -> ULTIMATE"
                warna_status = (0, 165, 255)
            elif total_fingers >= 3:
                status_aksi = f"TELAPAK TERBUKA ({total_fingers} jari) -> TEMBAK"
                warna_status = (0, 255, 0)
            elif total_fingers == 0:
                status_aksi = "MENGEPAL (0 jari) -> TAHAN"
                warna_status = (0, 255, 255)
            else:
                status_aksi = f"TELAPAK ({total_fingers} jari)"
                warna_status = (255, 255, 0)

            cv2.putText(img, f"Posisi (ID 9): ({cx}, {cy})", (20, 40),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
            cv2.putText(img, status_aksi, (20, 80),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.75, warna_status, 2)

        cv2.imshow(window_name, img)

        key = cv2.waitKey(1) & 0xFF
        if key == ord('q') or cv2.getWindowProperty(window_name, cv2.WND_PROP_VISIBLE) < 1:
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()