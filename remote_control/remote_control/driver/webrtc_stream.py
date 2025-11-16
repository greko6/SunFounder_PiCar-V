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
    A video track that reads from Raspberry Pi camera
    """
    def __init__(self):
        super().__init__()
        self.counter = 0
        try:
            # Try picamera2 first (newer)
            from picamera2 import Picamera2
            from picamera2.encoders import H264Encoder
            from picamera2.outputs import FileOutput

            self.camera = Picamera2()
            config = self.camera.create_video_configuration(
                main={"size": (640, 480), "format": "RGB888"}
            )
            self.camera.configure(config)
            self.camera.start()
            self.use_picamera2 = True
            logger.info("Using picamera2 for WebRTC streaming")
        except ImportError:
            try:
                # Fallback to picamera (legacy)
                import picamera
                import picamera.array
                self.camera = picamera.PiCamera()
                self.camera.resolution = (640, 480)
                self.camera.framerate = 30
                self.use_picamera2 = False
                logger.info("Using legacy picamera for WebRTC streaming")
            except ImportError:
                # Fallback to OpenCV for testing on non-Pi systems
                import cv2
                self.camera = cv2.VideoCapture(0)
                self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                self.use_picamera2 = None
                logger.info("Using OpenCV for WebRTC streaming (testing mode)")

    async def recv(self):
        """
        Receive next video frame
        """
        pts, time_base = await self.next_timestamp()

        if self.use_picamera2 is True:
            # picamera2
            array = self.camera.capture_array()
            frame = VideoFrame.from_ndarray(array, format="rgb24")
        elif self.use_picamera2 is False:
            # legacy picamera
            import picamera.array
            import numpy as np
            with picamera.array.PiRGBArray(self.camera) as stream:
                self.camera.capture(stream, format='rgb', use_video_port=True)
                frame = VideoFrame.from_ndarray(stream.array, format="rgb24")
        else:
            # OpenCV fallback
            import cv2
            import numpy as np
            ret, img = self.camera.read()
            if not ret:
                return
            # Convert BGR to RGB
            img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            frame = VideoFrame.from_ndarray(img, format="rgb24")

        frame.pts = pts
        frame.time_base = time_base
        self.counter += 1

        return frame

    def stop(self):
        """
        Stop the camera
        """
        if self.use_picamera2 is True:
            self.camera.stop()
        elif self.use_picamera2 is False:
            self.camera.close()
        else:
            self.camera.release()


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

    async def handle_offer(self, offer_data):
        """
        Handle WebRTC offer from client

        Args:
            offer_data: dict with 'sdp' and 'type' keys

        Returns:
            dict with answer SDP
        """
        pc = RTCPeerConnection()
        self.pcs.add(pc)

        @pc.on("connectionstatechange")
        async def on_connectionstatechange():
            logger.info(f"Connection state: {pc.connectionState}")
            if pc.connectionState == "failed" or pc.connectionState == "closed":
                await pc.close()
                self.pcs.discard(pc)

        # Add video track
        video_track = self.get_video_track()
        pc.addTrack(video_track)

        # Handle offer
        offer = RTCSessionDescription(sdp=offer_data['sdp'], type=offer_data['type'])
        await pc.setRemoteDescription(offer)

        # Create answer
        answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)

        return {
            'sdp': pc.localDescription.sdp,
            'type': pc.localDescription.type
        }

    async def shutdown(self):
        """
        Close all peer connections
        """
        coros = [pc.close() for pc in self.pcs]
        await asyncio.gather(*coros)
        self.pcs.clear()

        if self.video_track:
            self.video_track.stop()
            self.video_track = None


# Global manager instance
manager = WebRTCManager()
