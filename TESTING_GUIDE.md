# Driver AI Co-Pilot - Testing Guide

## How to Test Different Detection States

Based on your current camera values:
- **Normal EAR**: 0.350
- **Normal Gaze**: 0.820%
- **Normal Head Tilt**: 17.710°

### Current Detection Thresholds:
- **SLEEPING**: EAR < 0.30 for 10+ seconds (25 frames)
- **DROWSY**: EAR < 0.34 for 3+ seconds (8 frames)
- **TIRED**: Head Tilt > 10° for 4+ seconds (10 frames)
- **DISTRACTED**: Gaze > 5% for 2+ seconds (5 frames)
- **NO FACE**: Camera can't detect face

## Testing Instructions:

### 1. Test SLEEPING Detection:
- **Action**: Close your eyes completely and keep them closed for 10+ seconds
- **Progress**: You'll see counter in logs: "Eyes closed for X frames (Y seconds)"
- **Expected**: 
  - After 10 seconds → First alert: "WAKE UP! WAKE UP! You are sleeping while driving! PULL OVER NOW!"
  - **CONTINUOUS ALERTS**: Every 4 seconds while eyes remain closed
  - Logs will show: "CONTINUOUS SLEEPING ALERT #1", "#2", "#3", etc.
  - **Keep eyes closed to test continuous alerting**

### 2. Test DROWSY Detection:
- **Action**: Squint your eyes (half-closed) for 3+ seconds
- **Expected**: Status changes to "Drowsy" with voice alert "Drowsiness alert!"

### 3. Test TIRED Detection:
- **Action**: Tilt your head down (more than current 17.7°) for 4+ seconds
- **Expected**: Status changes to "Tired" with voice alert "Fatigue detected!"

### 4. Test DISTRACTED Detection:
- **Action**: Look left or right away from the camera for 2+ seconds
- **Expected**: Status changes to "Distracted" with voice alert "Keep your eyes on the road!"

### 5. Test NO FACE Detection:
- **Action**: Move away from camera or cover your face
- **Expected**: Status changes to "No Face Detected" with voice alert "Please focus at the camera!"

## Realistic Detection Timing:

- **DROWSY**: 3 seconds (realistic for heavy eyelids)
- **DISTRACTED**: 2 seconds (quick glance away)
- **TIRED**: 4 seconds (head nodding)
- **SLEEPING**: 10 seconds (actual microsleep episode)
- **NO FACE**: Immediate (camera positioning issue)

## Troubleshooting:

### If SLEEPING triggers too quickly:
- Increase SLEEPING_FRAMES in vision.py (25 frames = 10 seconds)

### If other alerts are too slow:
- Decrease frame requirements (DROWSY_FRAMES, etc.)

### Voice Alerts:
- Should trigger when status changes
- "Focus at camera" alert added for no face detection
- Check backend logs for "[ALERT] NEW ALERT:" messages

## Current Status:
- ✅ Face Detection: Working (showing 1 face)
- ✅ EAR Calculation: 0.350 (normal)
- ✅ Gaze Tracking: 0.820% (normal)
- ✅ Head Tilt: 17.710° (normal)
- ✅ Realistic timing: 10 seconds for sleeping detection
- ✅ Voice alerts for all states including "focus at camera"