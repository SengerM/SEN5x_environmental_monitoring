from pathlib import Path
import pandas
import plotly.express as px

def read_data(path:Path):
	data = pandas.read_csv(path)
	data['when'] = pandas.to_datetime(data['when'])
	data.set_index('when',inplace=True)

	return data

def save_plot(fig, where:Path):
	fig.write_html(
		where,
		include_plotlyjs = 'cdn',
	)

def plot_particulate_data(data:pandas.DataFrame, where:Path):
	data = data.stack()
	data.name = 'density (µg m^-3)'
	data = data.to_frame()
	fig = px.line(
		data_frame = data.reset_index(drop=False).sort_values('when'),
		x = 'when',
		y = 'density (µg m^-3)',
		color = 'particles_classification',
		markers = True,
	)
	save_plot(fig, where)

def main():
	path_to_data_directory = Path(__file__).parent.parent/'data'
	data = read_data(path_to_data_directory/'data.csv')

	particulate_matter_data = data[['mc_1p0','mc_2p5','mc_4p0','mc_10p0']]
	particulate_matter_data.columns.name = 'particles_classification'

	plot_particulate_data(particulate_matter_data, path_to_data_directory/'particulate_matter.html')

if __name__ == '__main__':
	from plotly_utils.templates import set_my_template_as_default
	set_my_template_as_default()
	main()
