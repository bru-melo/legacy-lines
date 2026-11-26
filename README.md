# legacy-lines

Created by Bruna C. de Melo, 2025.

Set of Python and Jupyter Notebook codes I developed to read active seismic refraction lines from the DIAS repository that were inverted using the RayInvr package.
These datasets mostly do not contain metadata, so I was able to infer the different measurements from trial and error...

Contains:
/src:
Contains the codes necessary to read the velocity 2D models and extract the information to csv and netcdf datasets, and visualization tools.

/example:
set of original files from COOLE1.
can be read and interpolated using main.ipynb.
the netcdf and csv files are the output from main.ipynb and can be plotted with plot.py.

/ICSSP:
codes to digise points from the original figure from Jacob et al., 1985, Fig 8.
the digitising proccess had to be done locally as I could not open the digitasing window in the server.
interpolate.ipynb reads the digitised values and interpolates and exports to a netcdf and csv in the same format as main.ipynb produces.
The figure itself is not included (copyright of the journal). To repeat the digitising, take Fig. 8 from
Jacob, A.W.B., Kaminski, W., Murphy, T., Phillips, W.E.A. & Prodehl, C., 1985. A crustal model for a northeast-southwest
profile through Ireland. Tectonophysics, 113, 75-103. https://doi.org/10.1016/0040-1951(85)90111-8

line_coords
start and end coordinates from each profile. the coordinates where either obtained from a file provided or approximated from a point comoon point in google maps. --\(._.)/--

requirements.txt
list of required python packages to run the codes used here.

## Reproduce the products
`regenerate_models.py` reruns the steps of interpolate-2D, interpolate-ICSS and interpolate-3D with the same parameters:

    python regenerate_models.py DATA_DIR OUT_DIR

DATA_DIR is the data folder (Eire-velocity_models, with original_data/ and out_models/ICSSP/digitised/); OUT_DIR is a new
folder. line_coords holds the start (distance 0) and end of each section; COOLE 1 and VARNET B start at their south ends.

## Build the data release
`package_release.py` turns the products into the distributable release (netCDF with metadata, layer CSVs, the 3-D and
1-D models, a figure of each model, the archived RayInvr files, shot tables, sections_index.csv, README and SHA256SUMS):

    python package_release.py DATA_DIR OUT_DIR RELEASE_DIR

The release README is release_template/README.md.
