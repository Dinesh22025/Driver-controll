from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
import uvicorn
import asyncio
import json
import time
import threading
import sys

from app.database import db
from app.auth_fastapi import create_token, decode_token, get_current_user
from app.vision import DriverMonitor

# Initialize FastAPI app
app = FastAPI(title="Driver AI Co-Pilot API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database
db.init_db()

# Global monitor instance
monitor = None

# Try to initialize pyttsx3 for speech
try:
    import pyttsx3
    engine = pyttsx3.init()
    engine.setProperty('rate', 150)
    engine.setProperty('volume', 0.9)
    SPEECH_ENABLED = True
    sys.stdout.write("[SPEECH] pyttsx3 initialized successfully\n")
    sys.stdout.flush()
except Exception as e:
    SPEECH_ENABLED = False
    sys.stdout.write(f"[SPEECH] Warning: pyttsx3 not available: {e}\n")
    sys.stdout.flush()
    engine = None

# Last alert status per user (to avoid repeating same alert)
last_alert_status = {}
# Continuous alert tracking for sleeping
sleeping_alert_counter = {}
SLEEPING_ALERT_INTERVAL = 10  # Alert every 10 frames (~4 seconds) while sleeping

def speak_alert_async(message: str):
    """Speak alert in background thread to avoid blocking"""
    if not SPEECH_ENABLED or engine is None:
        return
    
    def speak():
        try:
            sys.stdout.write(f"[SPEECH] Speaking: {message}\n")
            sys.stdout.flush()
            engine.say(message)
            engine.runAndWait()
        except Exception as e:
            sys.stdout.write(f"[SPEECH] Error: {e}\n")
            sys.stdout.flush()
    
    thread = threading.Thread(target=speak, daemon=True)
    thread.start()

# Try to initialize monitor at startup
sys.stdout.write("=" * 60 + "\n")
sys.stdout.write("DRIVER AI CO-PILOT - BACKEND STARTING\n")
sys.stdout.write("=" * 60 + "\n")
sys.stdout.flush()

try:
    sys.stdout.write("[STARTUP] Pre-initializing DriverMonitor...\n")
    sys.stdout.flush()
    monitor = DriverMonitor()
    sys.stdout.write("[STARTUP] SUCCESS: DriverMonitor ready!\n")
    sys.stdout.flush()
except Exception as e:
    sys.stdout.write(f"[STARTUP] ERROR: DriverMonitor initialization failed: {e}\n")
    sys.stdout.flush()
    import traceback
    traceback.print_exc()
    sys.stdout.write("[STARTUP] Will use fallback DummyMonitor\n")
    sys.stdout.flush()

sys.stdout.write("=" * 60 + "\n\n")
sys.stdout.flush()

def get_monitor():
    global monitor
    if monitor is None:
        try:
            sys.stdout.write("[INIT] Initializing DriverMonitor...\n")
            sys.stdout.flush()
            monitor = DriverMonitor()
            sys.stdout.write("[INIT] SUCCESS: DriverMonitor initialized\n")
            sys.stdout.flush()
        except Exception as e:
            sys.stdout.write(f"[INIT] ERROR: Failed to initialize DriverMonitor: {e}\n")
            sys.stdout.flush()
            import traceback
            traceback.print_exc()
            
            class DummyMonitor:
                def analyze(self, frame):
                    return {
                        "status": "error",
                        "confidence": 0,
                        "head_tilt": 0,
                        "gaze_offset": 0,
                        "faces": 0,
                        "ear": 0,
                        "mar": 0,
                    }
            monitor = DummyMonitor()
            sys.stdout.write("[INIT] Using DummyMonitor\n")
            sys.stdout.flush()
    return monitor

# Pydantic models
class SignupRequest(BaseModel):
    name: str
    email: EmailStr
    password: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class AnalyzeRequest(BaseModel):
    frame: str

class SettingsUpdate(BaseModel):
    language: Optional[str] = None
    alertVolume: Optional[int] = None
    theme: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    driverId: str
    language: str
    alertVolume: int
    theme: str

# Helper functions
def serialize_user(user: dict) -> dict:
    return {
        "id": user['id'],
        "name": user['name'],
        "email": user['email'],
        "driverId": user['driver_id'],
        "language": user['language'],
        "alertVolume": user['alert_volume'],
        "theme": user['theme'],
    }

def get_alert_text(status: str) -> str:
    mapping = {
        "sleeping": "🚨 CRITICAL: SLEEPING DETECTED! WAKE UP! PULL OVER IMMEDIATELY!",
        "drowsy": "⚠️ DROWSINESS ALERT! Your head is down. Please stay alert!",
        "tired": "😴 FATIGUE DETECTED! You appear tired. Consider taking a break.",
        "distracted": "👀 DISTRACTION ALERT! Keep your eyes on the road!",
        "no_face_detected": "📷 Please ensure your face is visible to the camera.",
    }
    return mapping.get(status, "Stay focused and drive safely.")

def get_speech_text(status: str) -> str:
    """Get speech message for alert"""
    mapping = {
        "sleeping": "WAKE UP! WAKE UP! You are sleeping while driving! PULL OVER NOW!",
        "drowsy": "Drowsiness alert! Please stay alert!",
        "tired": "Fatigue detected! Consider taking a break!",
        "distracted": "Distraction alert! Keep your eyes on the road!",
        "no_face_detected": "Please focus at the camera! Your face is not visible!",
    }
    return mapping.get(status, "Stay focused and drive safely.")

# Routes
@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "database": "sqlite",
        "framework": "fastapi",
        "speech": "enabled" if SPEECH_ENABLED else "disabled",
        "timestamp": datetime.now().isoformat()
    }

@app.post("/api/auth/signup")
async def signup(request: SignupRequest):
    existing_user = db.get_user_by_email(request.email)
    if existing_user:
        raise HTTPException(status_code=409, detail="Email already exists")
    
    try:
        user = db.create_user(request.name, request.email, request.password)
        token = create_token(user)
        return {"token": token, "user": serialize_user(user)}
    except Exception as e:
        print(f"Signup error: {e}")
        raise HTTPException(status_code=500, detail="Failed to create user")

@app.post("/api/auth/login")
async def login(request: LoginRequest):
    user = db.get_user_by_email(request.email)
    if not user or not db.verify_password(user, request.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    token = create_token(user)
    return {"token": token, "user": serialize_user(user)}

@app.get("/api/me")
async def get_me(current_user: dict = Depends(get_current_user)):
    return {"user": serialize_user(current_user)}

@app.put("/api/settings")
async def update_settings(
    settings: SettingsUpdate,
    current_user: dict = Depends(get_current_user)
):
    updates = {}
    if settings.language:
        updates["language"] = settings.language
    if settings.alertVolume is not None:
        updates["alert_volume"] = settings.alertVolume
    if settings.theme:
        updates["theme"] = settings.theme
    
    if updates:
        db.update_user_settings(current_user['id'], **updates)
        updated_user = db.get_user_by_id(current_user['id'])
        return {"user": serialize_user(updated_user)}
    
    return {"user": serialize_user(current_user)}

@app.post("/api/monitor/analyze")
async def analyze_frame(
    request: AnalyzeRequest,
    current_user: dict = Depends(get_current_user)
):
    """
    Analyze a single frame from the frontend.
    This is called for EVERY frame (continuous processing).
    """
    try:
        if not request.frame:
            raise HTTPException(status_code=400, detail="Frame is required")
        
        # Analyze frame - THIS HAPPENS FOR EVERY FRAME
        result = get_monitor().analyze(request.frame)
        
        sys.stdout.write(f"[FRAME] status={result['status']}, ear={result['ear']:.3f}, gaze={result['gaze_offset']:.2f}%, confidence={result['confidence']:.2f}\n")
        sys.stdout.flush()
        
        # Save to database if alert
        if result["status"] not in ["focused", "no_face_detected", "error"]:
            try:
                db.save_detection_event(
                    user_id=current_user['id'],
                    event_type=result["status"],
                    confidence=result["confidence"],
                    head_tilt=result.get("head_tilt", 0),
                    gaze_offset=result.get("gaze_offset", 0),
                    faces=result.get("faces", 0),
                    ear=result.get("ear", 0),
                    mar=result.get("mar", 0)
                )
            except Exception as e:
                sys.stdout.write(f"[DB] Error saving event: {e}\n")
                sys.stdout.flush()
        
        # Determine if alert should be active (including no_face_detected)
        active_alert = result["status"] in {"sleeping", "drowsy", "tired", "distracted", "no_face_detected"}
        
        # Alert duration - longer for sleeping to show continuous alert
        duration = 0
        if result["status"] == "sleeping":
            duration = 300  # 5 minutes - continuous critical alert
        elif result["status"] == "drowsy":
            duration = 40
        elif result["status"] == "tired":
            duration = 30
        elif result["status"] == "distracted":
            duration = 20
        elif result["status"] == "no_face_detected":
            duration = 15
        
        # Trigger speech alert with continuous sleeping alerts
        user_id = current_user['id']
        if active_alert:
            if result["status"] == "sleeping":
                # Continuous sleeping alerts every ~4 seconds
                if user_id not in sleeping_alert_counter:
                    sleeping_alert_counter[user_id] = 0
                
                sleeping_alert_counter[user_id] += 1
                
                # First sleeping alert or every 10 frames (~4 seconds)
                if (user_id not in last_alert_status or 
                    last_alert_status[user_id] != "sleeping" or 
                    sleeping_alert_counter[user_id] % SLEEPING_ALERT_INTERVAL == 0):
                    
                    speech_msg = get_speech_text("sleeping")
                    sys.stdout.write(f"[ALERT] CONTINUOUS SLEEPING ALERT #{sleeping_alert_counter[user_id]//SLEEPING_ALERT_INTERVAL + 1}: {speech_msg}\n")
                    sys.stdout.flush()
                    speak_alert_async(speech_msg)
                    last_alert_status[user_id] = "sleeping"
            
            else:
                # Other alerts (drowsy, tired, distracted, no_face) - trigger once on status change
                if user_id not in last_alert_status or last_alert_status[user_id] != result["status"]:
                    speech_msg = get_speech_text(result["status"])
                    sys.stdout.write(f"[ALERT] NEW ALERT: {result['status']} - Speaking: {speech_msg}\n")
                    sys.stdout.flush()
                    speak_alert_async(speech_msg)
                    last_alert_status[user_id] = result["status"]
                    
                # Clear sleeping counter when not sleeping
                if user_id in sleeping_alert_counter:
                    del sleeping_alert_counter[user_id]
        else:
            # Driver is focused - clear all alert tracking
            if user_id in last_alert_status:
                sys.stdout.write(f"[ALERT] Cleared - driver is focused\n")
                sys.stdout.flush()
                del last_alert_status[user_id]
            if user_id in sleeping_alert_counter:
                del sleeping_alert_counter[user_id]
        
        return {
            "analysis": result,
            "alert": {
                "active": active_alert,
                "durationSeconds": duration,
                "message": get_alert_text(result["status"]),
            },
            "timestamp": datetime.now().isoformat(),
        }
    except HTTPException:
        raise
    except Exception as e:
        sys.stdout.write(f"[ERROR] {e}\n")
        sys.stdout.flush()
        import traceback
        traceback.print_exc()
        
        # Return fallback
        return {
            "analysis": {
                "status": "focused",
                "confidence": 0.5,
                "head_tilt": 0,
                "gaze_offset": 0,
                "faces": 1,
                "ear": 0.3,
                "mar": 0.0,
            },
            "alert": {
                "active": False,
                "durationSeconds": 0,
                "message": "Stay focused and drive safely.",
            },
            "timestamp": datetime.now().isoformat(),
        }

@app.get("/api/history")
async def get_history(current_user: dict = Depends(get_current_user)):
    events = db.get_detection_history(current_user['id'])
    total_count = db.get_detection_count(current_user['id'])
    
    return {
        "items": events,
        "total": total_count,
        "limit": 200,
        "overLimit": total_count >= 200,
    }

@app.delete("/api/history/clear")
async def clear_history(current_user: dict = Depends(get_current_user)):
    db.clear_detection_history(current_user['id'])
    return {"message": "History cleared"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
