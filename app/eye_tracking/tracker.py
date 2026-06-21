import cv2
import numpy as np
import mediapipe as mp
import base64

class GazeTracker:
    def __init__(self):
        # Initialize Mediapipe Face Mesh with iris landmarks enabled
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            max_num_faces=1,
            refine_landmarks=True,  # Critical for getting 468-477 iris landmarks
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )
        
        # State smoothing buffer
        self.state_history = []
        self.buffer_size = 3  # Stable state requires 3 consecutive matching frames
        self.current_stable_state = "CENTER"

    def process_frame(self, frame_bytes: bytes, draw_visuals: bool = True) -> tuple[str, str]:
        """
        Process a single image frame (bytes).
        Returns:
            gaze_state: The current smoothed gaze direction ("LEFT", "RIGHT", "UP", "DOWN", "CENTER", "BLINK")
            annotated_frame_base64: Base64-encoded JPEG image with tracking visualization markers.
        """
        # Decode image bytes
        np_arr = np.frombuffer(frame_bytes, np.uint8)
        img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        if img is None:
            return "CENTER", ""

        h, w, _ = img.shape
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        results = self.face_mesh.process(img_rgb)
        
        gaze_detected = "CENTER"
        is_blink = False

        if results.multi_face_landmarks:
            landmarks = results.multi_face_landmarks[0].landmark
            
            # Left eye corners and eyelids
            left_outer = landmarks[33]
            left_inner = landmarks[133]
            left_top = landmarks[159]
            left_bottom = landmarks[145]
            left_iris_center = landmarks[468]
            
            # Right eye corners and eyelids
            right_inner = landmarks[362]
            right_outer = landmarks[263]
            right_top = landmarks[386]
            right_bottom = landmarks[374]
            right_iris_center = landmarks[473]

            # 1. BLINK DETECTION (using Eye Aspect Ratio - EAR)
            # Distance between top and bottom lids relative to outer/inner width
            left_width = np.linalg.norm(np.array([left_inner.x - left_outer.x, left_inner.y - left_outer.y]))
            left_height = np.linalg.norm(np.array([left_bottom.x - left_top.x, left_bottom.y - left_top.y]))
            ear_left = left_height / (left_width + 1e-6)
            
            right_width = np.linalg.norm(np.array([right_outer.x - right_inner.x, right_outer.y - right_inner.y]))
            right_height = np.linalg.norm(np.array([right_bottom.x - right_top.x, right_bottom.y - right_top.y]))
            ear_right = right_height / (right_width + 1e-6)
            
            avg_ear = (ear_left + ear_right) / 2.0
            
            # Threshold for blink is typically < 0.15
            if avg_ear < 0.14:
                is_blink = True
                gaze_detected = "BLINK"
            else:
                # 2. GAZE DIRECTION DETECTION
                # Calculate horizontal position of iris center relative to eye corners
                # Left eye ratio (0.0 means outer/left corner, 1.0 means inner/right corner)
                ratio_left_x = (left_iris_center.x - left_outer.x) / (left_inner.x - left_outer.x + 1e-6)
                
                # Right eye ratio (0.0 means inner/left corner, 1.0 means outer/right corner)
                ratio_right_x = (right_iris_center.x - right_inner.x) / (right_outer.x - right_inner.x + 1e-6)
                
                avg_ratio_x = (ratio_left_x + ratio_right_x) / 2.0
                
                # Vertical ratios (0.0 = top eyelid, 1.0 = bottom eyelid)
                ratio_left_y = (left_iris_center.y - left_top.y) / (left_bottom.y - left_top.y + 1e-6)
                ratio_right_y = (right_iris_center.y - right_top.y) / (right_bottom.y - right_top.y + 1e-6)
                avg_ratio_y = (ratio_left_y + ratio_right_y) / 2.0

                # Map ratios to directions
                # Note: In mirrored camera feed, looking LEFT shifts iris to the RIGHT of the image (ratio > 0.58)
                if avg_ratio_x > 0.58:
                    gaze_detected = "LEFT"
                elif avg_ratio_x < 0.42:
                    gaze_detected = "RIGHT"
                elif avg_ratio_y < 0.40:
                    gaze_detected = "UP"
                elif avg_ratio_y > 0.65:
                    gaze_detected = "DOWN"
                else:
                    gaze_detected = "CENTER"

            # Smooth states: Append current frame decision to history
            self.state_history.append(gaze_detected)
            if len(self.state_history) > self.buffer_size:
                self.state_history.pop(0)
                
            # If all frames in buffer agree, change stable state
            if len(self.state_history) == self.buffer_size and len(set(self.state_history)) == 1:
                self.current_stable_state = self.state_history[0]

            # 3. DRAW VISUALIZERS (Overlay cyber-punk style mesh details)
            if draw_visuals:
                # Eyelid boundary indices for drawing contours
                left_eye_indices = [33, 160, 158, 133, 153, 144]
                right_eye_indices = [362, 385, 387, 263, 373, 380]
                
                # Convert normalized coordinates to pixel coords
                def to_pixels(pt):
                    return int(pt.x * w), int(pt.y * h)
                
                # Draw left eye boundary
                pts_left = np.array([to_pixels(landmarks[idx]) for idx in left_eye_indices], np.int32)
                cv2.polylines(img, [pts_left], True, (0, 255, 0), 1)  # Green contour
                
                # Draw right eye boundary
                pts_right = np.array([to_pixels(landmarks[idx]) for idx in right_eye_indices], np.int32)
                cv2.polylines(img, [pts_right], True, (0, 255, 0), 1)  # Green contour
                
                # Draw irises
                left_iris_px = to_pixels(left_iris_center)
                right_iris_px = to_pixels(right_iris_center)
                
                # Draw center dots
                cv2.circle(img, left_iris_px, 2, (0, 255, 255), -1)
                cv2.circle(img, right_iris_px, 2, (0, 255, 255), -1)
                
                # Draw outer cyan tracking circles
                # Calculate approximate radius
                left_rad = int(np.linalg.norm(np.array(left_iris_px) - np.array(to_pixels(landmarks[469]))))
                right_rad = int(np.linalg.norm(np.array(right_iris_px) - np.array(to_pixels(landmarks[474]))))
                
                cv2.circle(img, left_iris_px, max(left_rad, 4), (255, 255, 0), 1)
                cv2.circle(img, right_iris_px, max(right_rad, 4), (255, 255, 0), 1)
                
                # Draw Gaze text overlay
                text_color = (0, 255, 0) if self.current_stable_state != "BLINK" else (0, 0, 255)
                cv2.putText(
                    img, 
                    f"GAZE: {self.current_stable_state}", 
                    (20, 40), 
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    0.8, 
                    text_color, 
                    2, 
                    cv2.LINE_AA
                )
                cv2.putText(
                    img, 
                    f"EAR: {avg_ear:.2f}", 
                    (20, 70), 
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    0.6, 
                    (200, 200, 200), 
                    1, 
                    cv2.LINE_AA
                )
        else:
            # If no face is detected
            self.state_history.clear()
            self.current_stable_state = "UNKNOWN"
            if draw_visuals:
                cv2.putText(img, "FACE NOT DETECTED", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)

        # Encode back to base64 JPEG
        _, buffer = cv2.imencode('.jpg', img)
        base64_str = base64.b64encode(buffer).decode('utf-8')
        
        return self.current_stable_state, base64_str
