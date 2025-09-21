from pathlib import Path
import pandas
from analyze_data import read_data, path_to_data_directory

def summarize_data(data:pandas.DataFrame):
	# Groups data daily and computes statistics.
	return data.groupby(pandas.Grouper(freq="D")).describe()

def save_summarized_data_as_hdf5(data:pandas.DataFrame, path_to_file:Path):
	data.to_hdf(path_to_file, key='df', append=True, format='table')

def read_summarized_data(path_to_file:Path):
	return pandas.read_hdf(path_to_file, key='df')

def main():
	path_to_original_data_file = path_to_data_directory/'data.csv'
	data = read_data(path_to_original_data_file)
	data = summarize_data(data)
	save_summarized_data_as_hdf5(data, path_to_data_directory/'summarized.h5')

if __name__ == '__main__':
	main()
