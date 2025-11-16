#!/usr/bin/env python
'''
**********************************************************************
* Filename    : webrtc_stream.py
* Description : WebRTC video streaming using aiortc
* Update      : 2025-01-15    New release
**********************************************************************
'''
import asyncio
import json
import logging
from aiortc import RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from aiortc.contrib.media import MediaPlayer
from av import VideoFrame
import fractions

logger = logging.getLogger(__name__)

class PiCameraTrack(VideoStreamTrack):
    """
    A video track that reads from camera
    """
    def __init__(self):
        super().__init__()
        self.counter = 0
        self.camera = None
        self.camera_active = False
        self.current_resolution = None

    def start_camera(self, resolution='320x240'):
        """Start the camera for WebRTC"""
        # Parse resolution first
        width, height = 320, 240  # default
        if 'x' in resolution:
            try:
                width, height = map(int, resolution.split('x'))
            except:
                print(f"[WebRTC] Invalid resolution {resolution}, using 320x240")
                resolution = '320x240'

        # If camera is active with same resolution, no need to restart
        if self.camera_active and self.current_resolution == resolution:
            print(f"[WebRTC] Camera already active at {resolution}")
            return True

        # If camera is active with different resolution, stop it first
        if self.camera_active:
            print(f"[WebRTC] Stopping camera to change resolution from {self.current_resolution} to {resolution}")
            self.stop_camera()

        print(f"[WebRTC] Starting camera for WebRTC at {width}x{height}")
        try:
            import cv2
            self.camera = cv2.VideoCapture(0)

            # Set resolution
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            self.camera.set(cv2.CAP_PROP_FPS, 30)  # Request 30 FPS
            self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Minimize latency
            self.camera.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))  # Use MJPEG format from camera

            if not self.camera.isOpened():
                raise RuntimeError("Could not open camera")

            # Verify actual settings
            actual_fps = self.camera.get(cv2.CAP_PROP_FPS)
            actual_width = int(self.camera.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_height = int(self.camera.get(cv2.CAP_PROP_FRAME_HEIGHT))
            self.camera_active = True
            self.current_resolution = resolution
            print(f"[WebRTC] Successfully opened camera at {actual_width}x{actual_height} @ {actual_fps} FPS")
            logger.info(f"Camera started for WebRTC streaming at {resolution}")
            return True
        except Exception as e:
            print(f"[WebRTC] Failed to open camera: {e}")
            logger.error(f"Failed to open camera: {e}")
            self.camera = None
            self.camera_active = False
            return False

    def stop_camera(self):
        """Stop the camera to release it"""
        if self.camera and self.camera_active:
            print(f"[WebRTC] Releasing camera (was at {self.current_resolution})")
            self.camera.release()
            self.camera = None
            self.camera_active = False
            self.current_resolution = None
            logger.info("Camera released from WebRTC")

    async def recv(self):
        """
        Receive next video frame
        """
        pts, time_base = await self.next_timestamp()
        import cv2
        import numpy as np

        if not self.camera_active or self.camera is None:
            # Return black frame with message if camera not active
            img_rgb = np.zeros((240, 320, 3), dtype=np.uint8)
            cv2.putText(img_rgb, "Camera not started", (20, 120),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        else:
            # Grab latest frame, skip buffered frames for lower latency
            # This ensures we always get the freshest frame
            self.camera.grab()  # Discard buffered frame
            ret, img = self.camera.retrieve()

            if not ret or img is None:
                print(f"[WebRTC] Failed to read from camera")
                img_rgb = np.zeros((240, 320, 3), dtype=np.uint8)
            else:
                # Convert BGR to RGB
                img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        frame = VideoFrame.from_ndarray(img_rgb, format="rgb24")
        frame.pts = pts
        frame.time_base = time_base
        self.counter += 1
        return frame


class WebRTCManager:
    """
    Manages WebRTC peer connections
    """
    def __init__(self):
        self.pcs = set()
        self.video_track = None

    def get_video_track(self):
        """
        Get or create the video track (singleton to share camera)
        """
        if self.video_track is None:
            self.video_track = PiCameraTrack()
        return self.video_track

    def start_camera(self, resolution='320x240'):
        """Start camera for WebRTC"""
        track = self.get_video_track()
        result = track.start_camera(resolution)

        # If resolution changed, we need to recreate the track to avoid ICE conflicts
        # Check if camera was restarted (which happens on resolution change)
        if result and track.current_resolution == resolution:
            # Check if this was a resolution change by seeing if we have active connections
            # If we do, we need to create a fresh track for new connections
            if self.pcs:
                print(f"[WebRTC] Resolution changed, will create fresh track for new connections")
                # Don't recreate yet - let current connections close first

        return result

    def stop_camera(self):
        """Stop camera and prepare for fresh start"""
        if self.video_track:
            self.video_track.stop_camera()
            # Destroy the track so next start creates a fresh one
            self.video_track = None
            print("[WebRTC] Video track destroyed, will create fresh on next start")

    async def handle_offer(self, offer_data):
        """
        Handle WebRTC offer from client

        Args:
            offer_data: dict with 'sdp' and 'type' keys

        Returns:
            dict with answer SDP
        """
        from aiortc.contrib.media import MediaBlackhole
        from aiortc import RTCIceServer, RTCConfiguration
        import socket
        import subprocess

        # Configure with ICE servers for better connectivity
        configuration = RTCConfiguration(
            iceServers=[
                RTCIceServer(urls=["stun:stun.l.google.com:19302"])
            ]
        )

        pc = RTCPeerConnection(configuration)
        self.pcs.add(pc)

        @pc.on("connectionstatechange")
        async def on_connectionstatechange():
            logger.info(f"Connection state: {pc.connectionState}")
            if pc.connectionState == "failed":
                # Only discard, don't close (avoid event loop conflicts)
                # Connection will be cleaned up by close_all_connections()
                self.pcs.discard(pc)
            elif pc.connectionState == "closed":
                # Just remove from tracking
                self.pcs.discard(pc)

        @pc.on("iceconnectionstatechange")
        async def on_iceconnectionstatechange():
            logger.info(f"ICE connection state: {pc.iceConnectionState}")

        # Add video track
        video_track = self.get_video_track()
        pc.addTrack(video_track)

        # Handle offer
        offer = RTCSessionDescription(sdp=offer_data['sdp'], type=offer_data['type'])
        await pc.setRemoteDescription(offer)

        # Create answer
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)

        # Wait for ICE gathering to complete
        for i in range(50):
            if pc.iceGatheringState == "complete":
                break
            await asyncio.sleep(0.1)

        return {
            'sdp': pc.localDescription.sdp,
            'type': pc.localDescription.type
        }

    async def close_all_connections(self):
        """
        Close all existing peer connections
        """
        if self.pcs:
            print(f"[WebRTC] Closing {len(self.pcs)} peer connection(s)")
            coros = [pc.close() for pc in self.pcs]
            await asyncio.gather(*coros, return_exceptions=True)
            self.pcs.clear()
            # Give more time for ICE candidates to fully clean up
            print("[WebRTC] Waiting for ICE cleanup...")
            await asyncio.sleep(1.0)

    async def shutdown(self):
        """
        Close all peer connections and stop camera
        """
        await self.close_all_connections()

        if self.video_track:
            self.video_track.stop_camera()
            self.video_track = None


# Global manager instance
manager = WebRTCManager()
