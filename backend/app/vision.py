import base64
import math
import sys
from typing import Dict, Tuple

import cv2
import numpy as np

try:
    import mediapipe as mp
    MEDIAPIPE_AVAILABLE = True
except ImportError:
    MEDIAPIPE_AVAILABLE = False

_LEFT_EYE  = (33, 160, 158, 133, 153, 144)
_RIGHT_EYE = (362, 385, 387, 263, 373, 380)

def _log(msg: str):
    print(msg, flush=True)

class DriverMonitor:
    # Adjusted thresholds for realistic detection
    EAR_CLOSED   = 0.30   # Eyes completely closed
    EAR_DROWSY   = 0.34   # Eyes half-closed/squinting
    HEAD_DOWN    = 10.0   # Head down threshold
    HEAD_UP      = -10.0  
    GAZE_MAX     = 5.0    # Looking away threshold
    
    # Frame requirements (at ~2.5 FPS, 25 frames = ~10 seconds)
    SLEEPING_FRAMES   = 25  # 10 seconds of closed eyes for sleeping
    DROWSY_FRAMES     = 8   # 3 seconds for drowsy
    TIRED_FRAMES      = 10  # 4 seconds for tired
    DISTRACT_FRAMES   = 5   # 2 seconds for distracted
    RECOVER_FRAMES    = 8   # 3 seconds to recover

    def __init__(self):
        _log("[VISION] Initializing DriverMonitor...")
        
        # Initialize MediaPipe first
        self.mesh = None
        self.use_mediapipe = False
        
        if MEDIAPIPE_AVAILABLE:
            try:
                self.mesh = mp.solutions.face_mesh.FaceMesh(
                    static_image_mode=False,
                    max_num_faces=1,
                    refine_landmarks=True,
                    min_detection_confidence=0.5,  # Lower confidence for better detection
                    min_tracking_confidence=0.5,
                )
                self.use_mediapipe = True
                _log("[VISION] MediaPipe initialized successfully")
            except Exception as e:
                _log(f"[VISION] MediaPipe failed: {e}")
                self.use_mediapipe = False
        else:
            _log("[VISION] MediaPipe not available")
        
        # Initialize OpenCV cascades
        self._init_cascades()
        
        # Counters
        self.sleeping_ctr = 0
        self.drowsy_ctr = 0
        self.tired_ctr = 0
        self.distract_ctr = 0
        self.recover_ctr = 0

    def _init_cascades(self):
        try:
            # Try multiple cascade sources
            cascade_paths = [
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml",
                "haarcascade_frontalface_default.xml",
                "backend/cascades/haarcascade_frontalface_default.xml",
                "cascades/haarcascade_frontalface_default.xml"
            ]
            
            eye_cascade_paths = [
                cv2.data.haarcascades + "haarcascade_eye.xml",
                cv2.data.haarcascades + "haarcascade_eye_tree_eyeglasses.xml",
                "haarcascade_eye.xml",
                "backend/cascades/haarcascade_eye_tree_eyeglasses.xml",
                "cascades/haarcascade_eye_tree_eyeglasses.xml"
            ]
            
            self.face_cascade = None
            for path in cascade_paths:
                try:
                    cascade = cv2.CascadeClassifier(path)
                    if not cascade.empty():
                        self.face_cascade = cascade
                        _log(f"[VISION] Face cascade loaded from: {path}")
                        break
                except:
                    continue
            
            self.eye_cascade = None
            for path in eye_cascade_paths:
                try:
                    cascade = cv2.CascadeClassifier(path)
                    if not cascade.empty():
                        self.eye_cascade = cascade
                        _log(f"[VISION] Eye cascade loaded from: {path}")
                        break
                except:
                    continue
            
            if self.face_cascade is None or self.eye_cascade is None:
                _log("[VISION] WARNING: Some cascades failed to load")
            else:
                _log("[VISION] OpenCV cascades loaded successfully")
                
        except Exception as e:
            _log(f"[VISION] Cascade init error: {e}")

    @staticmethod
    def _decode(b64: str) -> np.ndarray:
        try:
            # Handle data URL format
            if "," in b64:
                b64 = b64.split(",")[1]
            
            data = base64.b64decode(b64)
            nparr = np.frombuffer(data, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if frame is None:
                _log("[DECODE] Failed to decode image")
                return None
                
            _log(f"[DECODE] Image decoded: {frame.shape}")
            return frame
        except Exception as e:
            _log(f"[DECODE] Error: {e}")
            return None

    @staticmethod
    def _dist(a, b) -> float:
        if hasattr(a, "x"):
            return math.hypot(a.x - b.x, a.y - b.y)
        return math.hypot(a[0] - b[0], a[1] - b[1])

    def _ear(self, lm, idx: Tuple) -> float:
        p = [lm[i] for i in idx]
        vertical = (self._dist(p[1], p[5]) + self._dist(p[2], p[4])) / 2.0
        horizontal = self._dist(p[0], p[3])
        return vertical / (horizontal + 1e-6)

    def _analyze_mediapipe(self, frame: np.ndarray) -> Dict:
        """Analyze using MediaPipe"""
        try:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            results = self.mesh.process(rgb)

            if not results.multi_face_landmarks:
                _log("[MP] No face landmarks detected")
                return self._analyze_opencv(frame)  # Fallback to OpenCV

            landmarks = results.multi_face_landmarks[0].landmark
            
            # Calculate EAR
            left_ear = self._ear(landmarks, _LEFT_EYE)
            right_ear = self._ear(landmarks, _RIGHT_EYE)
            ear = (left_ear + right_ear) / 2.0
            
            # Calculate head pose
            nose_tip = landmarks[1]
            left_eye_corner = landmarks[33]
            right_eye_corner = landmarks[263]
            
            # Head tilt calculation
            eye_center_y = (left_eye_corner.y + right_eye_corner.y) / 2.0
            head_tilt_y = (nose_tip.y - eye_center_y) * 100  # Convert to percentage
            
            # Gaze calculation
            eye_center_x = (left_eye_corner.x + right_eye_corner.x) / 2.0
            gaze_offset = abs(eye_center_x - nose_tip.x) * 100
            
            _log(f"[MP] Face detected | EAR={ear:.3f} | gaze={gaze_offset:.1f}% | head_tilt={head_tilt_y:.1f}")
            
            return self._classify(ear, head_tilt_y, 0, gaze_offset, 0, faces=1)
            
        except Exception as e:
            _log(f"[MP] Error: {e}")
            return self._analyze_opencv(frame)

    def _analyze_opencv(self, frame: np.ndarray) -> Dict:
        """Fallback OpenCV analysis"""
        try:
            if self.face_cascade is None:
                _log("[CV] Face cascade not available")
                return self._no_face()
            
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # Enhance image
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            gray = clahe.apply(gray)
            
            # Multiple detection attempts with different parameters
            faces = []
            detection_params = [
                (1.05, 5, 30),   # Conservative
                (1.1, 3, 25),    # Moderate
                (1.2, 2, 20),    # Aggressive
                (1.3, 1, 15),    # Very aggressive
            ]
            
            for scale_factor, min_neighbors, min_size in detection_params:
                faces = self.face_cascade.detectMultiScale(
                    gray,
                    scaleFactor=scale_factor,
                    minNeighbors=min_neighbors,
                    minSize=(min_size, min_size),
                    flags=cv2.CASCADE_SCALE_IMAGE
                )
                if len(faces) > 0:
                    _log(f"[CV] Found {len(faces)} faces with params: scale={scale_factor}, neighbors={min_neighbors}")
                    break
            
            if len(faces) == 0:
                _log("[CV] No faces detected with any parameters")
                return self._no_face()
            
            # Use largest face
            x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
            face_roi = gray[y:y+h, x:x+w]
            
            # Simple EAR estimation based on face aspect ratio and position
            face_aspect = w / h
            
            # Estimate EAR based on face characteristics
            if face_aspect < 0.7:  # Narrow face might indicate closed eyes
                ear = 0.15
            elif face_aspect < 0.8:
                ear = 0.25
            else:
                ear = 0.35
            
            # Head position analysis
            frame_h, frame_w = gray.shape
            face_center_y = y + h/2
            face_center_x = x + w/2
            
            # Vertical position (head tilt)
            head_tilt_y = ((face_center_y - frame_h/2) / frame_h) * 100
            
            # Horizontal position (gaze)
            gaze_offset = abs((face_center_x - frame_w/2) / frame_w) * 100
            
            _log(f"[CV] Face detected | EAR={ear:.3f} | gaze={gaze_offset:.1f}% | head_tilt={head_tilt_y:.1f}")
            
            return self._classify(ear, head_tilt_y, 0, gaze_offset, 0, faces=len(faces))
            
        except Exception as e:
            _log(f"[CV] Error: {e}")
            return self._no_face()

    def _classify(self, ear: float, head_tilt_y: float, head_tilt_x: float, gaze: float, turn: float, faces: int) -> Dict:
        status = "focused"
        confidence = 0.85
        
        _log(f"[CLASSIFY] EAR={ear:.3f} | gaze={gaze:.1f}% | head_tilt={head_tilt_y:.1f}")
        
        # SLEEPING - Eyes closed for extended period (10+ seconds)
        if ear < self.EAR_CLOSED:
            self.sleeping_ctr += 1
            self.drowsy_ctr = 0
            _log(f"[SLEEP_COUNTER] Eyes closed for {self.sleeping_ctr} frames ({self.sleeping_ctr/2.5:.1f} seconds)")
            if self.sleeping_ctr >= self.SLEEPING_FRAMES:
                status, confidence = "sleeping", 0.95
                _log("[ALERT] SLEEPING DETECTED! Eyes closed for 10+ seconds!")
                self.tired_ctr = 0
                self.distract_ctr = 0
        
        # DROWSY - Eyes half closed for shorter period
        elif ear < self.EAR_DROWSY:
            self.drowsy_ctr += 1
            if self.sleeping_ctr > 0:
                self.sleeping_ctr -= 1  # Gradually reduce sleep counter
            if self.drowsy_ctr >= self.DROWSY_FRAMES:
                status, confidence = "drowsy", 0.88
                _log("[ALERT] DROWSY DETECTED! Eyes are heavy!")
                self.tired_ctr = 0
                self.distract_ctr = 0
        
        # Eyes are open - reset counters gradually
        else:
            if self.sleeping_ctr > 0:
                self.sleeping_ctr -= 2  # Faster recovery when eyes open
            if self.drowsy_ctr > 0:
                self.drowsy_ctr -= 1
        
        # TIRED - Head tilted down (positive head_tilt_y > 10)
        if status == "focused" and head_tilt_y > self.HEAD_DOWN:
            self.tired_ctr += 1
            if self.tired_ctr >= self.TIRED_FRAMES:
                status, confidence = "tired", 0.82
                _log("[ALERT] TIRED DETECTED! Tilt your head down to test this.")
                self.distract_ctr = 0
        else:
            if self.tired_ctr > 0:
                self.tired_ctr -= 1
        
        # DISTRACTED - Looking away (gaze > 5%)
        if status == "focused" and gaze > self.GAZE_MAX:
            self.distract_ctr += 1
            if self.distract_ctr >= self.DISTRACT_FRAMES:
                status, confidence = "distracted", 0.78
                _log("[ALERT] DISTRACTED DETECTED! Look left/right to test this.")
        else:
            if self.distract_ctr > 0:
                self.distract_ctr -= 1
        
        # Recovery mechanism
        if status == "focused":
            self.recover_ctr += 1
            if self.recover_ctr >= self.RECOVER_FRAMES:
                # Reset all counters when fully recovered
                self.sleeping_ctr = 0
                self.drowsy_ctr = 0
                self.tired_ctr = 0
                self.distract_ctr = 0
        else:
            self.recover_ctr = 0
        
        _log(f"[STATUS] {status.upper()} | confidence={confidence:.2f} | counters: sleep={self.sleeping_ctr} drowsy={self.drowsy_ctr} tired={self.tired_ctr} distracted={self.distract_ctr}")
        
        return {
            "status": status,
            "confidence": round(confidence, 3),
            "head_tilt": round(head_tilt_y, 2),
            "gaze_offset": round(gaze, 2),
            "faces": 1 if faces > 0 else 0,  # Fix face count - always 1 or 0
            "ear": round(ear, 3),
            "mar": 0.0,
        }

    @staticmethod
    def _no_face() -> Dict:
        _log("[NO_FACE] No face detected in frame")
        return {
            "status": "no_face_detected",
            "confidence": 0.3,
            "head_tilt": 0,
            "gaze_offset": 0,
            "faces": 0,
            "ear": 0.0,
            "mar": 0.0,
        }

    def analyze(self, image_b64: str) -> Dict:
        try:
            frame = self._decode(image_b64)
            if frame is None:
                _log("[ANALYZE] Failed to decode frame")
                return self._no_face()
            
            # Try MediaPipe first, then OpenCV
            if self.use_mediapipe and self.mesh is not None:
                _log("[ANALYZE] Using MediaPipe")
                return self._analyze_mediapipe(frame)
            else:
                _log("[ANALYZE] Using OpenCV")
                return self._analyze_opencv(frame)
                
        except Exception as e:
            _log(f"[ANALYZE] Fatal error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "status": "error",
                "confidence": 0.0,
                "head_tilt": 0,
                "gaze_offset": 0,
                "faces": 0,
                "ear": 0.0,
                "mar": 0.0,
            }