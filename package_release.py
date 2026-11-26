#!/usr/bin/env python3
"""Build the distributable data release from the regenerated products (regenerate_models.py output).

usage: python package_release.py DATA_DIR PRODUCTS_DIR RELEASE_DIR
  DATA_DIR      folder with original_data/ and out_models/ICSSP/digitised/ (Eire-velocity_models)
  PRODUCTS_DIR  output folder of regenerate_models.py (e.g. Eire-velocity_models/out_models_v2)
  RELEASE_DIR   new folder to create; refused if it exists. Nothing in DATA_DIR or PRODUCTS_DIR is changed.

The release holds: sections/ (one netCDF + one layer CSV per section, with metadata attributes), models/ (3-D model
and its 1-D average), original/ (the archived RayInvr files, shot tables, profile ends and the ICSSP digitised points),
sections_index.csv, figures/ (one PNG per section, one of the 3-D and 1-D models), README.md (from
release_template/README.md) and SHA256SUMS.
Left out on purpose: COOLE6_v.in (empty), the VARNET S-wave models and the RAPIDS OBS positions (not part of the
compilation), and published figures or scans (copyright of the journals).
"""
import hashlib, shutil, subprocess, sys
from datetime import date
from pathlib import Path

import numpy as np, pandas as pd, xarray as xr
from geopy.distance import geodesic

HERE = Path(__file__).resolve().parent
VERSION = "1.0"

EXPERIMENTS = {
    "ICSSP": ("Irish Caledonian Suture Seismic Project (ICSSP)", 1982, "Jacob et al. (1985), Tectonophysics 113, 75-103"),
    "COOLE": ("Caledonian Onshore-Offshore Lithospheric Experiment (COOLE)", 1985,
              "Lowe & Jacob (1989), Tectonophysics 168, 297-318"),
    "VARNET": ("VARiscan NETwork experiment (VARNET-96)", 1996,
               "Masson et al. (1998), GJI 134, 689-705; Landes et al. (2000), GJI 140, 660-676"),
    "LEGS": ("Leinster Granite Seismics (LEGS99)", 1999, "Hodgson (2001), PhD thesis, Dublin Institute for Advanced Studies"),
}
# section -> (experiment, source file in original_data or None, start tie, end tie, in 3-D model, note)
SECTIONS = {
    "ICSSP": ("ICSSP", None, "near Kilrush (x = 50 km on Jacob et al. 1985, Fig. 8)", "near Dunany Point", True,
              "digitised from Jacob et al. (1985, Fig. 8); x keeps the figure's distance axis, the line runs 50-300 km"),
    "COOLE1": ("COOLE", "COOLE/v.in_COOLE1", "south coast (approximate end, coole_land.ends)", "approximate end, coole_land.ends",
               True, "x = 0 at the south end"),
    "COOLE7": ("COOLE", "COOLE/COOLE7_v.in", "approximate end, coole_offshore.ends", "approximate end, coole_offshore.ends",
               False, "offshore; outside the onshore 3-D model"),
    "VARNETA": ("VARNET", "VARNET/v.in_VARNETA", "shot 1A6", "shot 4A5_30", True, ""),
    "VARNETB": ("VARNET", "VARNET/v.in_VARNETB", "shot 3B8", "shot 1B3", True, "x = 0 at the south end"),
    "LEGSA": ("LEGS", "LEGS/v.in_LEGSA", "shot 1", "shot 12", True, "LEGS A and XA model the same line; which is final is not known"),
    "LEGSXA": ("LEGS", "LEGS/v.in_LEGSXA", "shot 1", "shot 12", False,
               "second model along the LEGS A line; left out of the 3-D model so that the line is not counted twice"),
    "LEGSB": ("LEGS", "LEGS/v.in_LEGSB", "shot B1", "shot 16", True, ""),
    "LEGSC": ("LEGS", "LEGS/v.in_LEGSC", "shot C1", "shot 7", True, ""),
}
# reference overriding the experiment's, per section
REFERENCE = {"COOLE7": "Makris et al. (1988), EPSL 89, 387-397; O'Reilly et al. (1991), J. Geol. Soc. London 148, 191-195"}
FOLDER = {"ICSSP": "ICSSP", "COOLE1": "COOLE", "COOLE7": "COOLE", "VARNETA": "VARNET", "VARNETB": "VARNET",
          "LEGSA": "LEGS", "LEGSXA": "LEGS", "LEGSB": "LEGS", "LEGSC": "LEGS"}
ORIGINAL = {  # release path -> path in DATA_DIR
    "original/rayinvr/v.in_COOLE1": "original_data/COOLE/v.in_COOLE1",
    "original/rayinvr/v.in_COOLE7": "original_data/COOLE/COOLE7_v.in",
    "original/rayinvr/v.in_VARNETA": "original_data/VARNET/v.in_VARNETA",
    "original/rayinvr/v.in_VARNETB": "original_data/VARNET/v.in_VARNETB",
    "original/rayinvr/v.in_LEGSA": "original_data/LEGS/v.in_LEGSA",
    "original/rayinvr/v.in_LEGSXA": "original_data/LEGS/v.in_LEGSXA",
    "original/rayinvr/v.in_LEGSB": "original_data/LEGS/v.in_LEGSB",
    "original/rayinvr/v.in_LEGSC": "original_data/LEGS/v.in_LEGSC",
    "original/shots/LEGS99_SHOTS.dat": "original_data/LEGS/LEGS99_SHOTS.dat",
    "original/shots/VARNET96_inline_shots_A.txt": "original_data/VARNET/VARNET96_inline_shots_A.txt",
    "original/shots/VARNET96_inline_shots_B.txt": "original_data/VARNET/VARNET96_inline_shots_B.txt",
    "original/profile_ends/coole_land.ends": "original_data/COOLE/coole_land.ends",
    "original/profile_ends/coole_offshore.ends": "original_data/COOLE/coole_offshore.ends",
    "original/profile_ends/icssp.ends": "out_models/ICSSP/icssp.ends",
    "original/icssp_digitised/all-layers.csv": "out_models/ICSSP/digitised/all-layers.csv",
    "original/icssp_digitised/velocity_picks_with_values.csv": "out_models/ICSSP/digitised/velocity_picks_with_values.csv",
    "original/navigation_notes.txt": "original_data/README",
}


def git_id():
    try:
        rev = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(HERE), "status", "--porcelain"], capture_output=True, text=True).stdout.strip()
        return rev + ("+uncommitted" if dirty else "")
    except OSError:
        return "unknown"


def km(lat1, lon1, lat2, lon2):
    return geodesic((lat1, lon1), (lat2, lon2)).km  # WGS84, as src/processing.py


def section(tag, products, out, coords, code):
    exp, src, t0, t1, in3d, note = SECTIONS[tag]
    name, year, ref = EXPERIMENTS[exp]
    ref = REFERENCE.get(tag, ref)
    ds = xr.load_dataset(products / FOLDER[tag] / f"{tag}_vp.nc")
    ds["vp"].attrs = {"long_name": "P-wave velocity", "units": "km/s"}
    ds["z"].attrs = {"long_name": "depth below sea level", "units": "km", "positive": "down"}
    ds["x"].attrs = {"long_name": "distance along the profile", "units": "km"}
    ds["lon"].attrs = {"long_name": "longitude of each distance node", "units": "degrees_east"}
    ds["lat"].attrs = {"long_name": "latitude of each distance node", "units": "degrees_north"}
    c = coords.loc[tag]
    ds.attrs = {
        "title": f"P-wave velocity section {tag}", "experiment": name, "year": year, "reference": ref,
        "source": "digitised published figure" if src is None else f"RayInvr model file original/rayinvr/v.in_{tag}",
        "placement": f"great circle from {c.start_lat:.4f}N {c.start_lon:.4f}E ({t0}) to {c.end_lat:.4f}N {c.end_lon:.4f}E ({t1})",
        "in_3d_model": "yes" if in3d else "no", "note": note,
        "gridding": "1 km along the profile, 0.1 km in depth to 35 km; below the deepest boundary the last velocity is extended"
                    if src else "700 x 200 nodes over 50-300 km and 0-40 km depth",
        "release": f"Legacy refraction models of the Irish crust, version {VERSION}",
        "history": f"{date.today().isoformat()}: packaged by legacy-lines/package_release.py ({code})",
    }
    ds.to_netcdf(out / "sections" / f"{tag}_vp.nc")
    lay = pd.read_csv(products / FOLDER[tag] / f"{tag}_layers.csv")
    lay.to_csv(out / "sections" / f"{tag}_layers.csv", index=False)
    xb = lay[~lay.layer.astype(str).str.startswith("__")].x if tag != "ICSSP" else lay.x  # model extent
    return dict(section=tag, experiment=exp, year=year, source="digitised figure" if src is None else "RayInvr file",
                start_lat=c.start_lat, start_lon=c.start_lon, start_tie=t0, end_lat=c.end_lat, end_lon=c.end_lon, end_tie=t1,
                section_length_km=round(float(xb.max() - xb.min()), 1),
                line_length_km=round(float(km(c.start_lat, c.start_lon, c.end_lat, c.end_lon)), 1),
                in_3d_model=in3d, reference=ref, note=note)


def models(products, out, code):
    ds = xr.load_dataset(products / "interpolated/vp_3d_rbf.nc")
    ds["vp"].attrs = {"long_name": "P-wave velocity", "units": "km/s"}
    ds["z"].attrs = {"long_name": "depth below sea level", "units": "km", "positive": "down"}
    ds["lat"].attrs = {"units": "degrees_north"}
    ds["lon"].attrs = {"units": "degrees_east"}
    ds.attrs = {
        "title": "3-D P-wave velocity model of onshore Ireland interpolated from seven refraction sections",
        "sections_used": "ICSSP, COOLE1, VARNETA, VARNETB, LEGSA, LEGSB, LEGSC",
        "method": "radial basis functions (linear kernel, 40 nearest points, smoothing 2), then a Gaussian filter of "
                  "5 nodes in each direction; offshore nodes masked (NaN)",
        "caveat": "constrained only near the profiles: weight by the distance to the nearest section",
        "release": f"Legacy refraction models of the Irish crust, version {VERSION}",
        "history": f"{date.today().isoformat()}: packaged by legacy-lines/package_release.py ({code})",
    }
    ds.to_netcdf(out / "models" / "vp_3d.nc")
    d = np.loadtxt(products / "interpolated/vp_1d_simple.txt")
    np.savetxt(out / "models" / "vp_1d.txt", d, fmt="%.4f",
               header="1-D average of models/vp_3d.nc over its onshore nodes at each depth\n"
                      "columns: depth below sea level (km), P-wave velocity (km/s)")


VMIN, VMAX, CMAP = 4.5, 8.2, "viridis_r"  # as in the Seismica report figures


def figures(out, index):
    """One PNG per section and one of the 3-D and 1-D models, drawn from the release's own files."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig_dir = out / "figures"
    fig_dir.mkdir()
    rows = {r["section"]: r for r in index}
    for tag, r in rows.items():
        ds = xr.load_dataset(out / "sections" / f"{tag}_vp.nc")
        lay = pd.read_csv(out / "sections" / f"{tag}_layers.csv")
        x, z = ds.x.values, ds.z.values
        length, depth = x.max() - x.min(), z.max() - min(z.min(), 0)
        w, h = 10.0, 3.6                                  # plot area (inches); exaggeration follows from it
        ve = (h / w) * length / depth
        fig, ax = plt.subplots(figsize=(w + 1.6, h + 1.5))
        fig.subplots_adjust(left=0.08, right=0.9, top=0.86, bottom=0.2)
        im = ax.pcolormesh(x, z, ds.vp.values, cmap=CMAP, vmin=VMIN, vmax=VMAX, shading="auto", rasterized=True)
        ax.contour(x, z, ds.vp.values, [7.6], colors="white", linewidths=0.9, linestyles="--")
        for k, g in lay.groupby("layer"):
            if not str(k).startswith("__"):
                g = g.sort_values("x")
                ax.plot(g.x, g.z, color="k", lw=0.5)
        ax.set_xlim(x.min(), x.max()); ax.set_ylim(z.max(), min(z.min(), 0))
        ax.set_xlabel("Distance along the section (km)"); ax.set_ylabel("Depth below sea level (km)")
        ax.set_title(f"{tag}: {ds.attrs['experiment']}, {ds.attrs['year']}\n{r['reference']}", fontsize=9, loc="left")
        fig.text(0.08, 0.015, f"x = {x.min():g} km: {r['start_tie']}  ({r['start_lat']:.3f}°N {r['start_lon']:.3f}°E)\n"
                         f"x = {x.max():g} km: {r['end_tie']}  ({r['end_lat']:.3f}°N {r['end_lon']:.3f}°E)",
                va="bottom", fontsize=7.5, color="0.3")
        fig.text(0.9, 0.015, f"vertical exaggeration {ve:.1f}:1\nblack: layer boundaries; dashed white: 7.6 km/s",
                va="bottom", ha="right", fontsize=7.5, color="0.3")
        cb = fig.colorbar(im, cax=fig.add_axes([0.915, 0.2, 0.015, 0.66]), extend="both")
        cb.set_label("P-wave velocity (km/s)")
        fig.savefig(fig_dir / f"{tag}_vp.png", dpi=150)
        plt.close(fig)

    ds = xr.load_dataset(out / "models" / "vp_3d.nc")
    one = np.loadtxt(out / "models" / "vp_1d.txt")
    deps = [5, 15, 25, 35]
    c = np.cos(np.radians(53.25))
    fig = plt.figure(figsize=(15, 5.8))
    gs = fig.add_gridspec(1, 6, width_ratios=[1, 1, 1, 1, 0.12, 0.6], left=0.04, right=0.98, bottom=0.22, top=0.88,
                          wspace=0.25)
    for n, dep in enumerate(deps):
        ax = fig.add_subplot(gs[n])
        iz = int(np.argmin(abs(ds.z.values - dep)))
        im = ax.pcolormesh(ds.lon, ds.lat, ds.vp.values[iz], cmap=CMAP, vmin=VMIN, vmax=VMAX, shading="auto",
                           rasterized=True)
        for tag, r in rows.items():
            if r["in_3d_model"]:
                s = xr.load_dataset(out / "sections" / f"{tag}_vp.nc")
                ax.plot(s.lon, s.lat, color="w", lw=1.6); ax.plot(s.lon, s.lat, color="k", lw=0.7)
        ax.set(aspect=1 / c, title=f"{ds.z.values[iz]:g} km depth", xlabel="Longitude (°E)")
        ax.tick_params(labelsize=8)
        if n == 0:
            ax.set_ylabel("Latitude (°N)")
    p0, p3 = fig.axes[0].get_position(), fig.axes[3].get_position()
    cb = fig.colorbar(im, cax=fig.add_axes([p0.x0, 0.08, p3.x1 - p0.x0, 0.025]), orientation="horizontal", extend="both")
    cb.set_label("P-wave velocity (km/s); lines: sections used")
    ax = fig.add_subplot(gs[5])
    ax.plot(one[:, 1], one[:, 0], color="#1f6fd1", lw=2)
    for dep in deps:
        ax.axhline(dep, color="0.7", lw=0.8, ls=":")
    ax.set(ylim=(one[:, 0].max(), one[:, 0].min()), xlabel="P-wave velocity (km/s)", ylabel="Depth below sea level (km)",
           title="models/vp_1d.txt")
    ax.grid(color="0.92")
    fig.suptitle("models/vp_3d.nc: interpolated from the seven onshore sections (lines); "
                 "constrained only near them", fontsize=10)
    fig.savefig(fig_dir / "vp_3d_1d.png", dpi=150)
    plt.close(fig)


def sections_table(index):
    """Markdown table for the release README: each section, its experiment and the publication of its model."""
    lines = ["| Section | Experiment | Year | Model from | Published model | In the 3-D model |",
             "| --- | --- | --- | --- | --- | --- |"]
    for r in index:
        src = "digitised from Fig. 8" if r["source"] == "digitised figure" else f"`original/rayinvr/v.in_{r['section']}`"
        lines.append(f"| {r['section']} | {EXPERIMENTS[r['experiment']][0]} | {r['year']} | {src} | {r['reference']} | "
                     f"{'yes' if r['in_3d_model'] else 'no'} |")
    return "\n".join(lines)


def main():
    data, products, out = (Path(a) for a in sys.argv[1:4])
    if out.exists():
        sys.exit(f"{out} exists; choose a new folder")
    for sub in ("sections", "models"):
        (out / sub).mkdir(parents=True)
    code = git_id()
    coords = pd.read_csv(HERE / "line_coords").set_index("tag")
    index = [section(t, products, out, coords, code) for t in SECTIONS]
    pd.DataFrame(index).to_csv(out / "sections_index.csv", index=False)
    models(products, out, code)
    figures(out, index)
    for dst, src in ORIGINAL.items():
        (out / dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(data / src, out / dst)
    text = (HERE / "release_template/README.md").read_text()
    (out / "README.md").write_text(text.replace("{VERSION}", VERSION).replace("{CODE}", code)
                                   .replace("{DATE}", date.today().isoformat())
                                   .replace("{SECTIONS_TABLE}", sections_table(index)))
    files = sorted(p for p in out.rglob("*") if p.is_file())
    with open(out / "SHA256SUMS", "w") as fo:
        for p in files:
            fo.write(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}\n")
    print(f"release {VERSION} written to {out}: {len(files)} files, code {code}")


if __name__ == "__main__":
    main()
