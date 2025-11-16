import numpy as np
import cv2
import threading
import os
from flask import Flask, render_template, Response
from multiprocessing import Process, Manager
import time
import datetime



app = Flask(__name__)
@app.route('/')
def index():
    """Video streaming home page."""
    return render_template('index.html')

def gen():
    """Video streaming generator function."""
    while True:
        # Wait for camera to initialize
        if Vilib.img_array[0] is None:
            time.sleep(0.1)
            continue

        try:
            frame = cv2.imencode('.jpg', Vilib.img_array[0])[1].tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        except Exception as e:
            print(f"[Flask] Error encoding frame: {e}")
            time.sleep(0.1)

        

@app.route('/mjpg')
def video_feed():
    # from camera import Camera
    """Video streaming route. Put this in the src attribute of an img tag."""
    return Response(gen(),
                    mimetype='multipart/x-mixed-replace; boundary=frame') 

def web_camera_start():
    app.run(host='0.0.0.0', port=8765,threaded=True)


class Vilib(object):

    video_source = 0
    resolution = (320, 240)  # Default resolution

    detect_obj_parameter = Manager().dict()
    img_array = Manager().list(range(2))
    # Will be initialized properly in camera_start()
    img_array[0] = None


    @staticmethod
    def camera_start(web_func = True, resolution='320x240'):
        from multiprocessing import Process

        # Parse resolution
        try:
            width, height = map(int, resolution.split('x'))
            Vilib.resolution = (width, height)
            print(f"[Vilib] Starting camera at {width}x{height}")
        except:
            print(f"[Vilib] Invalid resolution {resolution}, using 320x240")
            Vilib.resolution = (320, 240)

        worker_2 = Process(name='worker 2',target=Vilib.camera_clone)
        if web_func == True:
            worker_1 = Process(name='worker 1',target=web_camera_start)
            worker_1.start()
        worker_2.start()


    @staticmethod
    def camera_clone():
        Vilib.camera()

    @staticmethod
    def camera():

        camera = cv2.VideoCapture(Vilib.video_source)

        # Use the configured resolution
        width, height = Vilib.resolution
        camera.set(3, width)
        camera.set(4, height)
        actual_width = int(camera.get(3))
        actual_height = int(camera.get(4))
        print(f"[Vilib] Camera opened at {actual_width}x{actual_height}")
        camera.set(cv2.CAP_PROP_BUFFERSIZE,1)
        cv2.setUseOptimized(True)

        # Initialize img_array with proper resolution
        if Vilib.img_array[0] is None:
            Vilib.img_array[0] = np.zeros((actual_height, actual_width, 3), dtype=np.uint8)
            print(f"[Vilib] Initialized img_array at {actual_width}x{actual_height}")

        while True:
            _, img = camera.read()

            if img is not None:
                Vilib.img_array[0] = img

if __name__ == "__main__":
    Vilib.camera_start()
    while True:
        pass
