# WebRTC Streaming Setup Guide

This guide explains how to enable WebRTC streaming alongside the existing MJPEG streaming.

## Features

- **MJPEG Mode**: Original streaming method (port 8080)
  - ✅ Simple, works everywhere
  - ❌ Higher latency (~200-500ms)
  - ❌ More bandwidth usage

- **WebRTC Mode**: Low-latency peer-to-peer streaming
  - ✅ Lower latency (~50-150ms)
  - ✅ Better quality with adaptive bitrate
  - ✅ More efficient bandwidth usage
  - ❌ Requires modern browser

## Installation

### 1. Install Python Dependencies

```bash
cd /home/pi/SunFounder_PiCar-V
pip install -r requirements-webrtc.txt
```

### 2. Install Camera Dependencies

The WebRTC implementation auto-detects your camera type.

For **USB Webcam** (recommended, works with V3.0):

```bash
sudo apt update
sudo apt install -y python3-opencv
# OpenCV is already in requirements-webrtc.txt
```

For **Raspberry Pi Camera Module v2/v3** (newer Pi models):

```bash
sudo apt update
sudo apt install -y python3-picamera2 libcamera-apps
# Then uncomment picamera2 in requirements-webrtc.txt
```

For **legacy Raspberry Pi Camera** (older Pi models):

```bash
sudo apt install -y python3-picamera
# Then uncomment picamera in requirements-webrtc.txt
```

### 3. Restart Django Server

```bash
cd /home/pi/SunFounder_PiCar-V/remote_control
python manage.py runserver 0.0.0.0:8000
```

## Usage

1. Navigate to the control interface: `http://<your-pi-ip>:8000/run/`
2. The stream starts in **MJPEG mode** by default
3. Click **"Switch to WebRTC"** button (top-right) to enable WebRTC
4. Click **"Switch to MJPEG"** to return to MJPEG mode

## Troubleshooting

### WebRTC button doesn't work

**Check browser console** (F12 → Console tab) for errors:

- `WebRTC not available`: Install dependencies with `pip install -r requirements-webrtc.txt`
- `Camera not found`: Check camera connection with `libcamera-hello` (new Pi) or `raspistill -v` (old Pi)
- `ICE connection failed`: Check network connectivity

### Poor WebRTC performance

1. **Check network quality**: WebRTC requires stable connection
2. **Reduce resolution**: Edit `webrtc_stream.py:29` to use smaller resolution:
   ```python
   main={"size": (320, 240), "format": "RGB888"}  # Lower resolution
   ```
3. **Check CPU usage**: `htop` - if CPU is maxed, reduce resolution or framerate

### Camera compatibility issues

#### For USB Webcam (V3.0 default):

```bash
# List connected USB devices
lsusb | grep -i camera

# Check video devices
ls -l /dev/video*

# Test with v4l2-ctl
v4l2-ctl --list-devices

# Quick test with fswebcam
sudo apt install fswebcam
fswebcam test.jpg

# OpenCV should detect it automatically as /dev/video0
```

#### For Raspberry Pi Camera Module (libcamera-based):

```bash
# Test camera
libcamera-hello --timeout 5000

# If working, ensure picamera2 is installed
pip install picamera2
```

#### For legacy Raspberry Pi Camera:

```bash
# Enable legacy camera
sudo raspi-config
# Navigate to: Interface Options → Legacy Camera → Enable

# Test camera
raspistill -v

# Ensure picamera is installed
pip install picamera
```

#### Manually select camera backend:

Edit `remote_control/remote_control/driver/webrtc_stream.py:22-50` to force specific camera:

```python
# Force picamera2
from picamera2 import Picamera2
self.camera = Picamera2()
# ... rest of picamera2 code

# OR force legacy picamera
import picamera
self.camera = picamera.PiCamera()
# ... rest of picamera code

# OR force OpenCV (testing only)
import cv2
self.camera = cv2.VideoCapture(0)
# ... rest of OpenCV code
```

### MJPEG still works but WebRTC fails

This is expected if dependencies aren't installed. The system gracefully falls back to MJPEG. Check:

```bash
pip list | grep aiortc
pip list | grep picamera
```

## Architecture

### Backend Files

- `remote_control/remote_control/driver/webrtc_stream.py` - WebRTC video streaming
- `remote_control/remote_control/views.py` - Added `webrtc_offer()` endpoint
- `remote_control/remote_control/urls.py` - Added `/webrtc/offer/` route

### Frontend Files

- `remote_control/remote_control/templates/templates/run.html` - Added toggle button and WebRTC client

### API Endpoint

**POST** `/webrtc/offer/`

Request:
```json
{
  "offer": {
    "sdp": "...",
    "type": "offer"
  }
}
```

Response:
```json
{
  "answer": {
    "sdp": "...",
    "type": "answer"
  }
}
```

## Performance Comparison

| Metric | MJPEG | WebRTC |
|--------|-------|--------|
| Latency | 200-500ms | 50-150ms |
| Quality | Fixed | Adaptive |
| CPU Usage | Low | Medium |
| Bandwidth | High | Medium |
| Browser Support | All | Modern only |

## Security Notes

- WebRTC uses STUN server (`stun.l.google.com:19302`) for NAT traversal
- No TURN server configured - direct peer connection only
- For internet access (not just local network), configure TURN server in `run.html:311`

## Advanced Configuration

### Change resolution/framerate

Edit `webrtc_stream.py:29-31`:

```python
config = self.camera.create_video_configuration(
    main={"size": (1280, 720), "format": "RGB888"}  # HD resolution
)
```

### Add TURN server for internet access

Edit `run.html:310-314`:

```javascript
peerConnection = new RTCPeerConnection({
  iceServers: [
    { urls: 'stun:stun.l.google.com:19302' },
    {
      urls: 'turn:your-turn-server.com:3478',
      username: 'user',
      credential: 'pass'
    }
  ]
});
```

## Future Enhancements

- [ ] Audio streaming support
- [ ] Recording capability
- [ ] Multiple simultaneous viewers
- [ ] Bandwidth adaptation controls
- [ ] Mobile-optimized UI

## Support

For issues, check:
1. Django server logs: `python manage.py runserver` output
2. Browser console: F12 → Console tab
3. Camera status: `libcamera-hello` or `raspistill -v`
