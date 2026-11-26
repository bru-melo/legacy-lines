# Legacy refraction models of the Irish crust — data release {VERSION}

P-wave velocity models of the crust of Ireland from four controlled-source refraction experiments (ICSSP 1982, COOLE 1985,
VARNET 1996, LEGS 1999), recovered from the archive of the Dublin Institute for Advanced Studies (DIAS) and from one
publication, in one format and placed on the map. Described in: Chagas de Melo, B., Bean, C. J. et al., *Legacy refraction
models of the Irish crust*, Seismica (Data-based Report, in preparation) [citation to add].

Packaged {DATE} with legacy-lines/package_release.py ({CODE}); code: https://github.com/bru-melo/legacy-lines.
Licence: [to confirm with DIAS; CC BY 4.0 proposed]. DOI: [to add].

## Contents

| Path | What it holds |
| --- | --- |
| `sections/<name>_vp.nc` | 2-D section: `vp(z, x)` in km/s; `z` depth below sea level (km, positive down); `x` distance along the profile (km); `lon(x)`, `lat(x)` position of each distance node. Global attributes give the experiment, reference, source file, placement and notes. |
| `sections/<name>_layers.csv` | Layer boundaries of the section: `layer`, `x` (km), `z` (km). |
| `sections_index.csv` | One row per section: experiment, year, source, end points and the shot or place each is tied to, section and line lengths, whether it enters the 3-D model, reference. |
| `models/vp_3d.nc` | 3-D model `vp(z, lat, lon)` interpolated from the seven onshore sections; 101 × 101 × 151 nodes over 11–5.5°W, 51–55.5°N, −5 to 45 km; offshore nodes are NaN. |
| `models/vp_1d.txt` | Average of the 3-D model at each depth: depth (km), Vp (km/s). |
| `figures/<name>_vp.png` | Each section drawn from its netCDF and layer CSV, with its end points and reference. |
| `figures/vp_3d_1d.png` | The 3-D model at 5, 15, 25 and 35 km depth, with the sections it uses, and the 1-D average. |
| `original/rayinvr/` | The archived RayInvr model files (`v.in`) the sections are read from. |
| `original/shots/` | Shot tables of VARNET (lines A, B) and LEGS. |
| `original/profile_ends/` | Approximate end points of the COOLE and ICSSP profiles. |
| `original/icssp_digitised/` | Points digitised from Jacob et al. (1985, Fig. 8): layer boundaries and velocity labels, in figure coordinates. |
| `original/navigation_notes.txt` | Archive note on navigation and datums. |
| `SHA256SUMS` | Checksums of every file. |

## Sections and where each model was published

Cite the original publication of each model you use, as well as this release.

{SECTIONS_TABLE}

The VARNET lines A and B are credited to Masson et al. (1998) and Landes et al. (2000) together, as in the review of
Landes et al. (2005), which does not say which paper modelled which line.

## How the sections were made

1. **Reading.** Each RayInvr file gives, per layer, three blocks of nodes (Zelt & Smith 1992): depth of the layer's top,
   velocity at its top and at its bottom, each at a list of distances; a flag on the second line of a block marks that
   the list continues. Velocity is interpolated linearly along each boundary and with depth inside a layer; each layer
   extends from its own boundary down to the next. Below the deepest boundary the last velocity is extended.
2. **Placing.** Each section is laid along the great circle between two end points, starting at its distance origin,
   which was identified on the published figure and tied to a shot or place (`sections_index.csv`).
3. **Gridding.** 1 km along the profile and 0.1 km in depth down to 35 km; ICSSP on 700 × 200 nodes over 50–300 km and
   0–40 km depth.
4. **3-D model.** Radial basis functions (linear kernel, 40 nearest points, smoothing 2) on the seven onshore sections,
   a Gaussian filter of 5 nodes in each direction, and an onshore mask.

`regenerate_models.py` in legacy-lines rebuilds every product from `original/`.

## Know before use

- **Layer numbers.** `layer` in the CSV files counts from 0: layer k in a CSV is layer k + 1 in its RayInvr file.
  ICSSP's CSV also holds the pseudo-boundaries `__top__` and `__bottom__` that close the section.
- **ICSSP distance axis.** ICSSP keeps the distance axis of Jacob et al. (1985, Fig. 8): the recording line runs from
  near Kilrush at 50 km to near Dunany Point at 300 km. It is digitised, not read from a model file.
- **LEGS A and LEGS XA** model the same line with the same shots; they differ by more than 0.05 km/s in 12 % of the
  section and by up to 1.24 km/s near the surface. Which of them is the final model of Hodgson (2001) is not known.
  Only LEGS A enters the 3-D model.
- **COOLE 7** is offshore and outside the 3-D model; its end points are approximate.
- **Position accuracy.** For VARNET and LEGS the section and line lengths agree within about 2 %; for COOLE and ICSSP,
  whose end points are approximate, they differ by up to 7 %, and positions far from the start may be off by up to 11 km.
  Datum differences (ED50 offshore, maps or hand-held GPS onshore) are at most about 180 m.
- **3-D model coverage.** 24 % of its onshore nodes lie within 10 km of a section, 53 % within 25 km and 75 % within
  50 km; the farthest lies 193 km away. Away from the profiles it is an interpolation.
- **Not included:** the S-wave models of VARNET, the empty COOLE 6 file, the RAPIDS OBS positions (no velocity model),
  and scans of published figures.

## References

- Hodgson, J., 2001. A seismic and gravity study of the Leinster Granite: SE Ireland. PhD thesis, Dublin Institute for
  Advanced Studies.
- Jacob, A.W.B., Kaminski, W., Murphy, T., Phillips, W.E.A. & Prodehl, C., 1985. A crustal model for a NE–SW profile
  through Ireland. Tectonophysics, 113, 75–103.
- Landes, M., Prodehl, C., Hauser, F., Jacob, A.W.B. & Vermeulen, N.J., 2000. VARNET-96: influence of Variscan and
  Caledonian orogenies on crustal structure in SW Ireland. Geophys. J. Int., 140, 660–676.
- Landes, M., Ritter, J.R.R., Readman, P.W. & O'Reilly, B.M., 2005. A review of the Irish crustal structure and
  signatures from the Caledonian and Variscan Orogenies. Terra Nova, 17, 111–120. https://doi.org/10.1111/j.1365-3121.2004.00590.x
- Lowe, C. & Jacob, A.W.B., 1989. A north–south seismic profile across the Caledonian Suture zone in Ireland.
  Tectonophysics, 168, 297–318.
- Makris, J., Egloff, R., Jacob, A.W.B., Mohr, P., Murphy, T. & Ryan, P., 1988. Continental crust under the southern
  Porcupine Seabight west of Ireland. Earth Planet. Sci. Lett., 89, 387–397.
- Masson, F., Jacob, A.W.B., Prodehl, C., Readman, P.W., Shannon, P.M., Schulze, A. & Enderle, U., 1998. A wide-angle
  seismic traverse through the Variscan of southwest Ireland. Geophys. J. Int., 134, 689–705.
- O'Reilly, B.M., Shannon, P.M. & Vogt, U., 1991. Seismic studies in the North Celtic Sea Basin: implications for basin
  development. J. Geol. Soc. London, 148, 191–195.
- Zelt, C.A. & Smith, R.B., 1992. Seismic traveltime inversion for 2-D crustal velocity structure. Geophys. J. Int.,
  108, 16–34.
