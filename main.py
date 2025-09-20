from time import sleep
from sensirion_i2c_driver import I2cConnection, LinuxI2cTransceiver
from sensirion_i2c_sen5x import Sen5xI2cDevice
from logging import getLogger
from http.server import BaseHTTPRequestHandler, HTTPServer
from queue import Queue
import threading
from datetime import datetime

logger = getLogger(__file__)

class AllInOneSensor:
	def __init__(self):
		with LinuxI2cTransceiver('/dev/i2c-1') as i2c_transceiver:
			device = Sen5xI2cDevice(I2cConnection(i2c_transceiver))
			device.device_reset()

	def start_measurement(self):
		with LinuxI2cTransceiver('/dev/i2c-1') as i2c_transceiver:
			device = Sen5xI2cDevice(I2cConnection(i2c_transceiver))
			device.start_measurement()
			sleep(2)

	def stop_measurement(self):
		with LinuxI2cTransceiver('/dev/i2c-1') as i2c_transceiver:
			device = Sen5xI2cDevice(I2cConnection(i2c_transceiver))
			device.stop_measurement()

	def measure(self):
		with LinuxI2cTransceiver('/dev/i2c-1') as i2c_transceiver:
			device = Sen5xI2cDevice(I2cConnection(i2c_transceiver))
			while device.read_data_ready() is False:
				sleep(0.1)
			values = dict(device.read_measured_values())
			return values

	def __enter__(self):
		self.start_measurement()
		return self

	def __exit__(self, exception_type, exception_value, traceback):
		self.stop_measurement()

class WebServerHandler(BaseHTTPRequestHandler):
	most_recent_measured_data_buffer = None
	data_lock = None

	def do_GET(self):
		if self.path == '/data':
			with self.data_lock:
				data_to_send = str(self.most_recent_measured_data_buffer['when'])
				data_to_send += '\n\n'
				for key,val in self.most_recent_measured_data_buffer['measured_data'].items():
					data_to_send += f'{key}: {val}\n'
			self.send_response(200)
			self.send_header('Content-type', 'text/plain')
			self.end_headers()
			self.wfile.write(data_to_send.encode())
		else:
			self.send_response(200)
			self.send_header('Content-type', 'text/html')
			self.end_headers()
			self.wfile.write(b"""
			<!DOCTYPE html>
			<html>
			<head>
				<title>Air quality sensor</title>
			</head>
			<body>
				<h1>Air quality sensor</h1>
				<pre id="filedata"></pre>
				<script>
					async function updateData() {
						const response = await fetch('/data');
						const text = await response.text();
						document.getElementById('filedata').textContent = text;
					}
					updateData();
					setInterval(updateData, 1000);
				</script>
			</body>
			</html>
			""")

def main():

	shared_data = dict(
		when = {},
		measured_data = {},
	)
	data_lock = threading.Lock()

	stop_running = False

	def measurement_thread_function():
		sensor = AllInOneSensor()
		with sensor:
			while not stop_running:
				with data_lock:
					shared_data['measured_data'] = sensor.measure()
					shared_data['when'] = datetime.now()
				sleep(1)


	def run_server():
		server_address = ('', 8080)
		WebServerHandler.most_recent_measured_data_buffer = shared_data
		WebServerHandler.data_lock = data_lock
		httpd = HTTPServer(server_address, WebServerHandler)
		httpd.serve_forever()

	try:
		measurement_thread = threading.Thread(target=measurement_thread_function)
		measurement_thread.start()
		run_server()
	finally:
		stop_running = True

if __name__ == '__main__':
	main()
