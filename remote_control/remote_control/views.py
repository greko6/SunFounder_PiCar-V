'''
**********************************************************************
* Filename    : views
* Description : views for server
* Author      : Cavon
* Brand       : SunFounder
* E-mail      : service@sunfounder.com
* Website     : www.sunfounder.com
* Update      : Cavon    2016-09-13    New release
**********************************************************************
'''

from django.shortcuts import render
from .driver import camera, stream
from picar import back_wheels, front_wheels
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
import picar
import json
import asyncio

is_setup = False

def setup():
	global fw, bw, cam, SPEED, bw_status, is_setup
	if is_setup == True:
		return
	from .picar_v_video_stream import Vilib
	picar.setup()
	db_file = "/home/pi/SunFounder_PiCar-V/remote_control/remote_control/driver/config"
	fw = front_wheels.Front_Wheels(debug=False, db=db_file)
	bw = back_wheels.Back_Wheels(debug=False, db=db_file)
	cam = camera.Camera(debug=False, db=db_file)
	cam.ready()
	bw.ready()
	fw.ready()

	# Don't auto-start Vilib camera - let WebRTC grab it first
	# Vilib.camera_start()

	SPEED = 60
	bw_status = 0
	is_setup = True

#test.start()
#print(stream.start())
def run_command(cmd):
    import subprocess
    p = subprocess.Popen(
        cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    result = p.stdout.read().decode('utf-8')
    status = p.poll()
    return status, result


def get_ip():
    _, result = run_command("hostname -I")
    ip = result.split(" ")
    return ip[0]


def home(request):
	return render(request, "base.html")

def run(request):
	global SPEED, bw_status

	# Check stream mode from URL parameter
	stream_mode = request.GET.get('stream', 'webrtc')  # default to webrtc

	# If webrtc mode, ensure MJPEG is stopped and start webrtc camera
	if stream_mode == 'webrtc':
		# Make sure WebRTC camera can grab the camera
		from .driver import webrtc_stream
		# Camera will be started when WebRTC connection is made
		print(f"[Django] Run page loaded in WebRTC mode")
	elif stream_mode == 'mjpeg':
		# Start MJPEG server with resolution from URL or default
		from .picar_v_video_stream import Vilib
		resolution = request.GET.get('resolution', '320x240')
		print(f"[Django] Run page loaded in MJPEG mode, starting Vilib at {resolution}...")
		try:
			Vilib.camera_start(resolution=resolution)
		except Exception as e:
			print(f"[Django] Error starting Vilib: {e}")

	debug = ''
	if 'action' in request.GET:
		action = request.GET['action']
		if action == 'setup':
			setup()
		# ============== Back wheels =============
		elif action == 'bwready':
			bw.ready()
			bw_status = 0
		elif action == 'forward':
			bw.speed = SPEED
			bw.forward()
			bw_status = 1
			debug = "speed =", SPEED
		elif action == 'backward':
			bw.speed = SPEED
			bw.backward()
			bw_status = -1
		elif action == 'stop':
			bw.stop()
			bw_status = 0

		# ============== Front wheels =============
		elif action == 'fwready':
			fw.ready()
		elif action == 'fwleft':
			fw.turn_left()
		elif action == 'fwright':
			fw.turn_right()
		elif action == 'fwstraight':
			fw.turn_straight()
		elif 'fwturn' in action:
			print("turn %s" % action)
			fw.turn(int(action.split(':')[1]))
		
		# ================ Camera =================
		elif action == 'camready':
			cam.ready()
		elif action == "camleft":
			cam.turn_left(40)
		elif action == 'camright':
			cam.turn_right(40)
		elif action == 'camup':
			cam.turn_up(20)
		elif action == 'camdown':
			cam.turn_down(20)	
	if 'speed' in request.GET:
		speed = int(request.GET['speed'])
		if speed < 0:
			speed = 0
		if speed > 100:
			speed = 100
		SPEED = speed
		if bw_status != 0:
			bw.speed = SPEED
		debug = "speed =", speed
	#host = stream.get_host().decode('utf-8').split(' ')[0]
	host = get_ip()
	return render(request, "run.html", {'host': host, 'stream_mode': stream_mode})

def cali(request):
	if 'action' in request.GET:
		action = request.GET['action']
		# ========== Camera calibration =========
		if action == 'camcali':
			print('"%s" command received' % action)
			cam.calibration()
		elif action == 'camcaliup':
			print('"%s" command received' % action)
			cam.cali_up()
		elif action == 'camcalidown':
			print('"%s" command received' % action)
			cam.cali_down()
		elif action == 'camcalileft':
			print('"%s" command received' % action)
			cam.cali_left()
		elif action == 'camcaliright':
			print('"%s" command received' % action)
			cam.cali_right()
		elif action == 'camcaliok':
			print('"%s" command received' % action)
			cam.cali_ok()

		# ========= Front wheel cali ===========
		elif action == 'fwcali':
			print('"%s" command received' % action)
			fw.calibration()
		elif action == 'fwcalileft':
			print('"%s" command received' % action)
			fw.cali_left()
		elif action == 'fwcaliright':
			print('"%s" command received' % action)
			fw.cali_right()
		elif action == 'fwcaliok':
			print('"%s" command received' % action)
			fw.cali_ok()

		# ========= Back wheel cali ===========
		elif action == 'bwcali':
			print('"%s" command received' % action)
			bw.calibration()
		elif action == 'bwcalileft':
			print('"%s" command received' % action)
			bw.cali_left()
		elif action == 'bwcaliright':
			print('"%s" command received' % action)
			bw.cali_right()
		elif action == 'bwcaliok':
			print('"%s" command received' % action)
			bw.cali_ok()
		else:
			print('command error, error command "%s" received' % action)
	return render(request, "cali.html")

def connection_test(request):
	return HttpResponse('OK')

@csrf_exempt
def webrtc_start(request):
	"""
	Start WebRTC camera (stops MJPEG)
	"""
	if request.method != 'POST':
		return JsonResponse({'error': 'POST required'}, status=405)

	try:
		from .driver import webrtc_stream
		import json

		# Parse resolution if provided
		resolution = '320x240'  # default
		try:
			data = json.loads(request.body) if request.body else {}
			resolution = data.get('resolution', '320x240')
		except:
			pass

		print(f"[Django] Starting WebRTC camera at {resolution}...")
		success = webrtc_stream.manager.start_camera(resolution)
		print(f"[Django] WebRTC camera start result: {success}")
		return JsonResponse({'success': success})
	except Exception as e:
		import traceback
		print(f"[Django] Error starting WebRTC camera: {e}")
		traceback.print_exc()
		return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
def webrtc_stop(request):
	"""
	Stop WebRTC camera and close all peer connections
	"""
	if request.method != 'POST':
		return JsonResponse({'error': 'POST required'}, status=405)

	try:
		from .driver import webrtc_stream
		import asyncio

		# Close all peer connections first
		print("[Django] Closing all WebRTC peer connections...")
		asyncio.run(webrtc_stream.manager.close_all_connections())

		# Then stop the camera
		webrtc_stream.manager.stop_camera()
		print("[Django] WebRTC stopped successfully")
		return JsonResponse({'success': True})
	except Exception as e:
		return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
def mjpeg_start(request):
	"""
	Start MJPEG Flask server (after WebRTC releases camera)
	"""
	if request.method != 'POST':
		return JsonResponse({'error': 'POST required'}, status=405)

	try:
		from .picar_v_video_stream import Vilib
		import subprocess
		import os
		import json

		# Parse resolution if provided
		resolution = '320x240'  # default
		try:
			data = json.loads(request.body) if request.body else {}
			resolution = data.get('resolution', '320x240')
		except:
			pass

		print(f"[Django] Starting MJPEG Flask server at {resolution}...")

		# Check if already running
		try:
			import requests
			resp = requests.get('http://localhost:8765/mjpg', timeout=1, stream=True)
			print("[Django] MJPEG server already running")
			return JsonResponse({'success': True, 'already_running': True})
		except:
			pass

		# Start Vilib camera (includes Flask server)
		print(f"[Django] Calling Vilib.camera_start(resolution={resolution})...")
		Vilib.camera_start(resolution=resolution)

		# Wait for processes to start
		import time
		time.sleep(2)

		# Check if Flask process is running
		import subprocess
		ps_output = subprocess.run(['ps', 'aux'], capture_output=True, text=True)
		flask_running = 'picar_v_video_stream' in ps_output.stdout or 'Flask' in ps_output.stdout
		print(f"[Django] Flask process running: {flask_running}")

		# Verify it's responding
		try:
			import requests
			resp = requests.get('http://localhost:8765/mjpg', timeout=3, stream=True)
			print("[Django] MJPEG server verified running")
			return JsonResponse({'success': True})
		except Exception as verify_error:
			print(f"[Django] MJPEG server not responding: {verify_error}")
			print(f"[Django] Check if port 8765 is accessible")
			return JsonResponse({'error': 'MJPEG server started but not responding', 'details': str(verify_error)}, status=500)
	except Exception as e:
		import traceback
		print(f"[Django] Error starting MJPEG: {e}")
		traceback.print_exc()
		return JsonResponse({'error': str(e)}, status=500)

@csrf_exempt
def webrtc_offer(request):
	"""
	Handle WebRTC offer from client
	"""
	if request.method != 'POST':
		return JsonResponse({'error': 'POST required'}, status=405)

	try:
		from .driver import webrtc_stream
		import threading

		data = json.loads(request.body)
		offer = data.get('offer')

		if not offer:
			return JsonResponse({'error': 'Missing offer'}, status=400)

		# Get or create a persistent event loop for WebRTC
		# Don't close the loop - peer connections need to stay alive!
		try:
			loop = asyncio.get_event_loop()
			if loop.is_closed():
				raise RuntimeError("Loop is closed")
		except RuntimeError:
			loop = asyncio.new_event_loop()
			asyncio.set_event_loop(loop)

			# Start the loop in a background thread if not already running
			def run_loop():
				asyncio.set_event_loop(loop)
				loop.run_forever()

			if not loop.is_running():
				thread = threading.Thread(target=run_loop, daemon=True)
				thread.start()

		# Schedule the async handler
		future = asyncio.run_coroutine_threadsafe(
			webrtc_stream.manager.handle_offer(offer),
			loop
		)
		answer = future.result(timeout=10)

		return JsonResponse({'answer': answer})

	except ImportError as e:
		return JsonResponse({
			'error': 'WebRTC not available. Install: pip install aiortc',
			'details': str(e)
		}, status=500)
	except Exception as e:
		return JsonResponse({'error': str(e)}, status=500)
