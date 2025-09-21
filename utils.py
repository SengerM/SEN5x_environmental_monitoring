from pathlib import Path

variables_html_labels = {
	'when': 'When',
	'mc_1p0': 'PM<sub>1.0</sub> (µg m<sup>-3</sup>)',
	'mc_2p5': 'PM<sub>2.5</sub> (µg m<sup>-3</sup>)',
	'mc_4p0': 'PM<sub>4.0</sub> (µg m<sup>-3</sup>)',
	'mc_10p0': 'PM<sub>10</sub> (µg m<sup>-3</sup>)',
	'ambient_rh': 'RH (%)',
	'ambient_t': 'Temperature (°C)',
	'voc_index': 'VOC index',
	'nox_index': 'NOX index',
}

path_to_data_directory = Path(__file__).parent.parent/'data'
path_to_new_data_file = path_to_data_directory/'data.csv' # Here is where the new data is stored every minute or so.
path_to_summarized_archival_data = path_to_data_directory/'summary.h5' # The data from `path_to_new_data_file` is regularly summarized and stored here, to reduce the data volume and keep only important information.
path_to_plots_directory = path_to_data_directory/'plots'
