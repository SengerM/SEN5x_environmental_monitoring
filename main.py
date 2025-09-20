from time import sleep, time
from sensirion_i2c_driver import I2cConnection, LinuxI2cTransceiver
from sensirion_i2c_sen5x import Sen5xI2cDevice
from logging import getLogger
from http.server import BaseHTTPRequestHandler, HTTPServer
from queue import Queue, Full
import threading
from datetime import datetime
from pathlib import Path
from socket import gethostname
from utils import variables_html_labels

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
		logger.info('Start measurement')
		return self

	def __exit__(self, exception_type, exception_value, traceback):
		self.stop_measurement()
		logger.info('Stop measurement')

class WebServerHandler(BaseHTTPRequestHandler):
	def do_GET(self):
		if self.path == '/data':
			data = self.measured_data_queue.get(block=True)
			data_to_send = str(data['when'])
			data_to_send += '<br>'*2
			for key,val in data['measured_data'].items():
					data_to_send += f'{variables_html_labels[key]}: {val}<br>'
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
				<p id="filedata"></p>
				<script>
					async function updateData() {
						const response = await fetch('/data');
						const text = await response.text();
						document.getElementById('filedata').innerHTML = text;
					}
					updateData();
					setInterval(updateData, 100);
				</script>
			</body>
			</html>
			""")

class Meter:
	def __init__(self, sampling_period:float, measured_data_queue:Queue):
		self._sampling_period = sampling_period
		self._sensor = AllInOneSensor()
		self._measured_data_queue = measured_data_queue

	def measure_continuously(self):
		# Measure continuously until the `self.stop_measuring` method is called, presumably from another thread. The measured data will be placed in `self._measured_data_queue`.
		self._run = True
		with self._sensor:
			while self._run:
				try:
					self._measured_data_queue.put(
						dict(
							measured_data = self._sensor.measure(),
							when = datetime.now(),
						),
						block = False,
					)
				except Full:
					pass
				sleep(self._sampling_period)

	def stop_measuring(self):
		self._run = False

class DataManager:
	def __init__(self, meter_data_queue:Queue, web_server_live_data_queue:Queue, path_to_csv_file:Path, csv_dump_period_seconds:float):
		self._meter_data_queue = meter_data_queue
		self._web_server_live_data_queue = web_server_live_data_queue
		self._path_to_csv_file = path_to_csv_file
		self._csv_dump_period_seconds = csv_dump_period_seconds

		self._CSV_DATA_COLUMS = ('mc_1p0','mc_2p5','mc_4p0','mc_10p0','ambient_rh','ambient_t','voc_index','nox_index')

	def manage(self):
		self._is_running = True
		self._last_time_data_was_saved_to_CSV_file = time() - 9999
		self._just_starting = True
		while self._is_running:
			data = self._meter_data_queue.get(block=True) # Wait until there is data.
			try:
				self._web_server_live_data_queue.put(data, block=False)
			except Full:
				pass
			if time() - self._last_time_data_was_saved_to_CSV_file > self._csv_dump_period_seconds:
				logger.info('Saving data to CSV file...')
				if not self._path_to_csv_file.is_file():
					with open(self._path_to_csv_file, 'w') as ofile:
						print('when,' + ','.join(self._CSV_DATA_COLUMS), file=ofile)
				with open(self._path_to_csv_file, 'a') as ofile:
					# First print `NaN` values when we just start:
					if self._just_starting:
						print(datetime.now(), end=',', file=ofile)
						print(','.join([f"{float('NaN'):.2e}" for _ in self._CSV_DATA_COLUMS]), file=ofile)
						self._just_starting = False
					# Now print the real data:
					print(data['when'], end=',', file=ofile)
					print(','.join([f"{data['measured_data'][_]:.2e}" for _ in self._CSV_DATA_COLUMS]), file=ofile)
				self._last_time_data_was_saved_to_CSV_file = time()

	def stop_managing(self):
		self._is_running = False

def main():
	measured_data_queue = Queue(maxsize=1)
	web_server_live_measured_data_queue = Queue(maxsize=1)

	meter = Meter(sampling_period=.5, measured_data_queue=measured_data_queue)

	def run_server():
		server_address = ('', 8080)
		WebServerHandler.measured_data_queue = web_server_live_measured_data_queue
		httpd = HTTPServer(server_address, WebServerHandler)
		httpd.serve_forever()

	data_manager = DataManager(
		meter_data_queue = measured_data_queue,
		web_server_live_data_queue = web_server_live_measured_data_queue,
		path_to_csv_file = Path(__file__).parent.parent/'data/data.csv',
		csv_dump_period_seconds = 60,
	)

	def measure_thread():
		logger.info('Measure thread starting')
		meter.measure_continuously()
		logger.info('Measure thread finished')

	def data_manager_thread():
		logger.info('Data manager thread starting')
		data_manager.manage()
		logger.info('Data manager thread finished')

	try:
		threads = [
			threading.Thread(target=measure_thread),
			threading.Thread(target=data_manager_thread),
		]
		for thread in threads:
			thread.start()
		run_server()
	finally:
		logger.info('Stopping...')
		meter.stop_measuring()
		data_manager.stop_managing()
		is_running = False

if __name__ == '__main__':
	from logging import basicConfig, INFO

	basicConfig(
		level = INFO,
		format = '%(asctime)s %(levelname)s - %(message)s',
		datefmt = '%b-%d %H:%M:%S',
	)
	main()
