#!/usr/bin/env python3
"""Regenerate every product of legacy-lines in one run: the 2-D profile grids (as interpolate-2D.ipynb),
the ICSSP grid (as interpolate-ICSS.ipynb) and the 3-D RBF model with its 1-D averages (as interpolate-3D.ipynb),
with the same parameters as the notebooks. Written 2026-11-24 after line_coords and the ICSSP scale factor were fixed.

usage: python regenerate_models.py DATA_DIR OUT_DIR [--skip-3d]
  DATA_DIR  folder with original_data/ and out_models/ICSSP/digitised/ (Eire-velocity_models)
  OUT_DIR   new output folder (same layout as out_models/); nothing in DATA_DIR is overwritten
"""
import sys, glob
from pathlib import Path
import numpy as np, pandas as pd, xarray as xr
from scipy.interpolate import griddata, interp1d, RBFInterpolator
from scipy.ndimage import gaussian_filter
import src.processing as cl

HERE = Path(__file__).resolve().parent
COORDS = HERE / "line_coords"
PROFILES = [("COOLE", "1", "COOLE/v.in_COOLE1"), ("COOLE", "7", "COOLE/COOLE7_v.in"), ("VARNET", "A", "VARNET/v.in_VARNETA"), ("VARNET", "B", "VARNET/v.in_VARNETB"),
            ("LEGS", "A", "LEGS/v.in_LEGSA"), ("LEGS", "XA", "LEGS/v.in_LEGSXA"), ("LEGS", "B", "LEGS/v.in_LEGSB"), ("LEGS", "C", "LEGS/v.in_LEGSC")]


def save_grid(path, vp, x, lon, lat, z, desc):
    xr.Dataset({"vp": (("z", "x"), vp)}, coords={"x": x, "lon": ("x", lon), "lat": ("x", lat), "z": z},
               attrs={"title": "Interpolated 2D Vp model", "description": desc,
                      "units": "Vp in km/s, depth in km, distance in km"}).to_netcdf(path)


def profiles_2d(data, out):
    for tag, tag2, f in PROFILES:
        layers = cl.parse_velocity_model(data / "original_data" / f)
        x, z, vp = cl.interpolate_velocity_model(layers, dx=1.0, dz=0.1, z_max=35.0)
        s_lat, s_lon, e_lat, e_lon = cl.get_profile_coords(tag, tag2, COORDS)
        lon, lat = cl.interpolate_profile_coords(x, s_lat, s_lon, e_lat, e_lon)
        d = out / tag; d.mkdir(parents=True, exist_ok=True)
        pd.DataFrame([{"layer": l["n"], "x": xi, "z": zi} for l in layers for xi, zi in zip(l["x"], l["z"])]).to_csv(
            d / f"{tag}{tag2}_layers.csv", index=False)
        save_grid(d / f"{tag}{tag2}_vp.nc", vp, x, lon, lat, z, "generated from " + tag)
        print(f"{tag}{tag2}: {len(layers)} layers, x 0-{x[-1]:.0f} km, start {lat[0]:.3f}N {lon[0]:.3f}E")


def icssp(data, out):
    src = data / "out_models/ICSSP/digitised"
    layers = pd.read_csv(src / "all-layers.csv")
    layers = layers[(layers["x"] >= 50) & (layers["x"] <= 300)]
    vals = pd.read_csv(src / "velocity_picks_with_values.csv")
    vals["x"] = vals["x"] * (450.0 / 400.0)  # see interpolate-ICSS.ipynb
    x_min, x_max, y_top, y_bottom = 50, 300, 0, 40
    interfaces = {}
    names = sorted(layers["layer"].unique())
    for n in names:
        g = layers[layers["layer"] == n].sort_values("x")
        ly = g[g["x"] == g["x"].min()]["y"].values[0]; ry = g[g["x"] == g["x"].max()]["y"].values[0]
        interfaces[n] = list(zip([x_min] + g["x"].tolist() + [x_max], [ly] + g["y"].tolist() + [ry]))
    interfaces["__top__"] = [(x_min, y_top), (x_max, y_top)]
    interfaces["__bottom__"] = [(x_min, y_bottom), (x_max, y_bottom)]
    order = ["__top__"] + names + ["__bottom__"]
    polys = [(i, interfaces[order[i]] + interfaces[order[i + 1]][::-1]) for i in range(len(order) - 1)]
    d = out / "ICSSP"; d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{"layer": k, "x": a, "z": b} for k, pts in interfaces.items() for a, b in pts]).to_csv(
        d / "ICSSP_layers.csv", index=False)
    layer_data = []
    for i, (name, poly) in enumerate(polys):
        above = polys[i - 1][1] if i > 0 else None
        below = polys[i + 1][1] if i < len(polys) - 1 else None
        layer_data.append(cl.interpolate_layer(poly, vals, polygon_above=above, polygon_below=below,
                                               x_bounds=(x_min, x_max), resolution=[700, 200]))
    xi = np.linspace(x_min, x_max, 700); yi = np.linspace(y_top, y_bottom, 200)
    XC, YC = np.meshgrid(xi, yi)
    stack = [griddata(np.vstack((X.ravel(), Y.ravel())).T, V.filled(np.nan).ravel(), (XC, YC), method="linear")
             for X, Y, V in layer_data]
    vp = cl.fill_nan_nearest(np.nanmean(stack, axis=0))
    s_lat, s_lon, e_lat, e_lon = cl.get_profile_coords("ICSS", "P", COORDS)
    lon, lat = cl.interpolate_profile_coords(xi - 50, s_lat, s_lon, e_lat, e_lon)
    save_grid(d / "ICSSP_vp.nc", vp, xi, lon, lat, yi, "digitised from ICSSP profile")
    print(f"ICSSP: x 50-300 km, start {lat[0]:.3f}N {lon[0]:.3f}E")


# LEGS XA is a second model along the LEGS A line (same shots and coordinates); only one of the two may enter the
# 3-D interpolation, or line A counts twice. LEGS A is used until the final model of Hodgson (2001) is confirmed.
# COOLE 7 is offshore (North Celtic Sea Basin), outside the onshore 3-D model; its ends are approximate
# (coole_offshore.ends). COOLE6_v.in is empty in the archive, so profile 6 cannot be gridded.
EXCLUDE_3D = {"LEGSXA", "COOLE7"}


def model_3d(out):
    import pygmt
    min_max_dep, n_rtp, region = [-5, 45], [101, 101, 151], [-11, -5.5, 51, 55.5]
    files = [f for f in sorted(glob.glob(str(out / "*/*_vp.nc"))) if Path(f).name.split("_")[0] not in EXCLUDE_3D]
    pts, vals = [], []
    for f in files:
        pf = xr.open_dataset(f)
        lon, lat, z, vp = pf["lon"].values, pf["lat"].values, pf["z"].values, pf["vp"].values
        ok = z >= 0; z = z[ok]; vp = vp[ok, :].copy()
        for i in range(vp.shape[1]):
            col = vp[:, i]; v = np.isfinite(col)
            if v.any():
                last = np.where(v)[0][-1]; col[last + 1:] = col[last]; vp[:, i] = col
        lon2, z2 = np.meshgrid(lon, z); lat2, _ = np.meshgrid(lat, z)
        pts.append(np.column_stack([z2.ravel(), lat2.ravel(), lon2.ravel()])); vals.append(vp.ravel())
    pts = np.vstack(pts); vals = np.hstack(vals)
    lon_g = np.linspace(region[0], region[1], n_rtp[0]); lat_g = np.linspace(region[2], region[3], n_rtp[1])
    z_g = np.linspace(min_max_dep[0], min_max_dep[1], n_rtp[2])
    mask = pygmt.grdlandmask(region=region, spacing=[lon_g[1] - lon_g[0], lat_g[1] - lat_g[0]],
                             maskvalues=[0, np.nan, np.nan, np.nan, np.nan], resolution="h", registration="gridline")
    mv = mask.interp(lon=xr.DataArray(pts[:, 2], dims="points"), lat=xr.DataArray(pts[:, 1], dims="points"),
                     method="nearest").values
    land = np.isnan(mv)
    Z, LAT, LON = np.meshgrid(z_g, lat_g, lon_g, indexing="ij")
    print(f"3-D: RBF over {land.sum()} profile points on land, {Z.size} targets")
    rbf = RBFInterpolator(pts[land], vals[land], kernel="linear", neighbors=40, smoothing=2, epsilon=1)
    vp3 = gaussian_filter(rbf(np.column_stack([Z.ravel(), LAT.ravel(), LON.ravel()])).reshape(Z.shape), sigma=(5, 5, 5))
    lon2, lat2 = np.meshgrid(lon_g, lat_g)
    m2 = np.isnan(mask.interp(lon=xr.DataArray(lon2, dims=["y", "x"]), lat=xr.DataArray(lat2, dims=["y", "x"]),
                              method="nearest").values)
    vp3 = np.where(np.broadcast_to(m2, vp3.shape[1:]), vp3, np.nan)
    d = out / "interpolated"; d.mkdir(parents=True, exist_ok=True)
    xr.Dataset({"vp": (("z", "lat", "lon"), vp3)}, coords={"z": z_g, "lat": lat_g, "lon": lon_g},
               attrs={"description": "3D Vp model (RBF interpolated and smoothed)"}).to_netcdf(d / "vp_3d_rbf.nc")
    vp1 = np.nanmean(vp3, axis=(1, 2))
    with open(d / "vp_1d_simple.txt", "w") as fo:
        for zz, v in zip(z_g, vp1):
            if np.isfinite(v):
                fo.write(f"{zz} {v}\n")
    print("3-D model and 1-D average written")


if __name__ == "__main__":
    data, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    profiles_2d(data, out)
    icssp(data, out)
    if "--skip-3d" not in sys.argv:
        model_3d(out)
