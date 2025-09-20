from time import sleep
from sensirion_i2c_driver import I2cConnection, LinuxI2cTransceiver
from sensirion_i2c_sen5x import Sen5xI2cDevice
from logging import getLogger
from http.server import BaseHTTPRequestHandler, HTTPServer
from queue import Queue
import threading
from datetime import datetime

logger = getLogger(__file__)

class LockedDict(dict):
	# A dictionary that can be locked allowing acces only to one thread at a time.
	#
	# Example
	# -------
	# ```
	# locked_dict = LockedDict(foo='a',bar='b')
	# with locked_dict:
	# 	# Here you can be sure that no one else is reading-from/writing-to `locked_dict`.
	#	locked_dict['foo'] = 'bar'
	# ```

	def __init__(self, *args, **kwargs):
		super().__init__(self, *args, **kwargs)
		self._lock = threading.Lock()

	def __enter__(self):
		return self._lock

	def __exit__(self, exception_type, exception_value, traceback):
		pass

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

	def do_GET(self):
		if self.path == '/data':
			with self.most_recent_measured_data_buffer:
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

	shared_data = LockedDict(
		when = {},
		measured_data = {},
	)

	stop_running = False

	def measurement_thread_function():
		sensor = AllInOneSensor()
		with sensor:
			while not stop_running:
				with shared_data:
					shared_data['measured_data'] = sensor.measure()
					shared_data['when'] = datetime.now()
				sleep(1)


	def run_server():
		server_address = ('', 8080)
		WebServerHandler.most_recent_measured_data_buffer = shared_data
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
