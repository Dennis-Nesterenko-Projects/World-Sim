#!/usr/bin/env python3
"""Ingest the Earth seed artifact (Step 1, planet programme, choice B).

One-off ingest — NOT runtime. Reads native downloads at native
resolution, writes derived 1-degree arrays + provenance.json +
validation.json under the seed artifact directory. Runtime never runs
this script and never reads native/ (see world_sim/earth_seed.py).

Components (tribunal Ruling 1):
  ETOPO 2022 bedrock (NOAA NCEI, 15 arc-sec, public domain,
  DOI 10.25921/fd45-gt74): elevation + bathymetry channels.
  Natural Earth 10m land + coastline (public domain): mask channel
  + coastline baseline. GSHHG/WorldClim are NOT used (rejected).
  NASA POWER climatology (0.5 x 0.625 deg MERRA-2, free access):
  VALIDATION-ONLY climate baselines (Q-B-4 exception not invoked).
  Stored in derived/power_1deg.json; validation.json carries the
  record pointer + summary, never initialisation inputs.

Recorded ingestion parameters (also written to provenance.json):
  mask: Natural Earth land polygons rasterized at 0.25 deg
    (rasterio default centre rule); 1-deg cell land fraction from
    its 16 subcells; mask = land iff fraction >= 0.5 (>= 8/16).
    Coastline cell = 0 < land fraction < 1 (mixed cell).
  elevation: mean ETOPO bedrock value over the cell's land-classified
    ETOPO subcells (a subcell is land-classified iff its containing
    0.25-deg NE subcell is land); null where no land subcells.
  bathymetry: most negative (minimum) ETOPO bedrock value over the
    cell's ocean-classified subcells; null where no ocean subcells.
  bedrock construction: surface tiles, except a 1-deg cell fully
    covered by a bed tile takes its values from the bed tile.
  ETOPO-sign mask (validation only): cell land iff fraction of its
    ETOPO subcells with value > 0 is >= 0.5. Mismatches vs the NE
    mask are listed in validation.json (present even if empty).
  POWER: mean over POWER cell centres falling in the 1-deg cell,
    per parameter per month + ANN; value -999 (missing) excluded;
    null if all missing. Duplicate (LAT, LON) rows across band-edge
    boxes are deduplicated (first wins — same cell, same values).

Usage: /tmp/earth-ingest-venv/bin/python tools/ingest_earth_seed.py
  [--seed-dir DIR] [--validate-only]
Requires: numpy, rasterio, shapely, pyshp (ingest venv only).
Output: <seed-dir>/derived/grid_1deg.json, power_1deg.json,
  provenance.json, validation.json.
"""

import argparse
import csv
import datetime
import json
import math
import os
import sys
import zipfile

import numpy as np

NLON = 360
NLAT = 180
NCELLS = NLON * NLAT

POWER_PARAMS = ("T2M", "T2M_MAX", "T2M_MIN", "PRECTOTCORR")
POWER_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN",
                "JUL", "AUG", "SEP", "OCT", "NOV", "DEC", "ANN")
MISSING = -999.0


def log(msg):
    print(f"[ingest] {msg}", flush=True)


def cell_id_for(lat, lon):
    lat_idx = int(math.floor(lat + 90.0))
    lat_idx = min(max(lat_idx, 0), NLAT - 1)
    lon_idx = int(math.floor(lon + 180.0)) % NLON
    return lat_idx * NLON + lon_idx


# ---------------------------------------------------------------- Natural Earth
def rasterize_ne_mask(seed_dir):
    """0.25-deg land raster (1440 x 720 uint8) from NE land polygons."""
    import shapefile
    from rasterio import features
    from rasterio.transform import Affine
    from shapely.geometry import shape

    native_dir = os.path.join(seed_dir, "native")
    land_zip = os.path.join(native_dir, "ne_10m_land.zip")
    work = os.path.join(native_dir, "ne_10m_land_extracted")
    os.makedirs(work, exist_ok=True)
    with zipfile.ZipFile(land_zip) as zf:
        zf.extractall(work)
    shp = os.path.join(work, "ne_10m_land.shp")
    reader = shapefile.Reader(shp)
    geoms = []
    for rec in reader.iterShapeRecords():
        geom = shape(rec.shape.__geo_interface__)
        if not geom.is_empty:
            geoms.append((geom, 1))
    log(f"NE land polygons: {len(geoms)}")
    transform = Affine(0.25, 0.0, -180.0, 0.0, -0.25, 90.0)
    raster = features.rasterize(
        geoms, out_shape=(720, 1440), transform=transform,
        fill=0, default_value=1, dtype=np.uint8)
    return raster


# ---------------------------------------------------------------- ETOPO
def etopo_tile_grid(tile_dir):
    """Map (row, col) tile index -> path for ETOPO 15s GeoTIFFs.

    Tile footprints are read from each file's georeferencing, never
    parsed from filenames (filenames are only a discovery list).
    Returns list of (path, west, north) with west/north in degrees.
    """
    import rasterio

    out = []
    for name in sorted(os.listdir(tile_dir)):
        if not name.endswith(".tif"):
            continue
        path = os.path.join(tile_dir, name)
        with rasterio.open(path) as src:
            west, north = src.transform.c, src.transform.f
            # transform.c/f are the top-left corner of the top-left pixel.
            out.append((path, west, north))
    return out


def process_etopo(seed_dir, ne_raster):
    """Per-1-deg-cell ETOPO stats. Returns dicts of numpy arrays.

    ne_raster: 720x1440 uint8 (0.25 deg). For each surface tile, each
    1-deg cell inside it gets: land sum/count (over land-classified
    subcells), ocean min (over ocean-classified subcells), sign
    land count + total (for the ETOPO-sign mask). Bed tiles then
    override whole 1-deg cells they fully cover.
    """
    import rasterio

    elev_sum = np.zeros(NCELLS, dtype=np.float64)
    elev_cnt = np.zeros(NCELLS, dtype=np.int64)
    bathy_min = np.full(NCELLS, np.inf)
    bathy_has = np.zeros(NCELLS, dtype=bool)
    sign_land = np.zeros(NCELLS, dtype=np.int64)
    sign_total = np.zeros(NCELLS, dtype=np.int64)
    bed_overridden = np.zeros(NCELLS, dtype=bool)

    native_dir = os.path.join(seed_dir, "native")

    def accumulate(tile_path, bed_mode):
        with rasterio.open(tile_path) as src:
            arr = src.read(1)  # 3600x3600 float32
            west, north = src.transform.c, src.transform.f
            nodata = src.nodata
        if arr.shape != (3600, 3600):
            raise ValueError(f"unexpected ETOPO tile shape {arr.shape}: {tile_path}")
        # Tile covers 15x15 1-deg cells; cell (i, j) window rows
        # i*240:(i+1)*240, cols j*240:(j+1)*240 (north to south).
        tile_lat_top = int(round(north))  # e.g. 90, 75, ...
        tile_lon_left = int(round(west))
        for ci in range(15):
            lat_top = tile_lat_top - ci
            lat_idx = lat_top - 1 + 90  # 1-deg cell lat band index
            # NE 0.25-deg rows: row 0 = 90..89.75; row for lat_top-1..lat_top
            ne_row0 = (90 - lat_top) * 4
            for cj in range(15):
                lon_left = tile_lon_left + cj
                lon_idx = lon_left + 180
                cell = lat_idx * NLON + lon_idx
                if bed_mode and bed_overridden[cell]:
                    continue
                window = arr[ci * 240:(ci + 1) * 240, cj * 240:(cj + 1) * 240]
                ne_block = ne_raster[ne_row0:ne_row0 + 4,
                                     lon_idx * 4:lon_idx * 4 + 4]
                # Expand 4x4 subcell classes to 240x240 (60x repeat).
                land15 = np.repeat(np.repeat(ne_block, 60, axis=0), 60, axis=1)
                # float64 for exact sum/count (float32 sums lose precision);
                # nodata excluded from every channel.
                w64 = window.astype(np.float64)
                valid = np.ones(window.shape, dtype=bool) if nodata is None else (window != nodata)
                land_mask = land15.astype(bool) & valid
                ocean_mask = (~land15.astype(bool)) & valid
                if bed_mode:
                    # Replace the cell's surface stats wholesale.
                    elev_sum[cell] = 0.0
                    elev_cnt[cell] = 0
                    bathy_min[cell] = np.inf
                    bathy_has[cell] = False
                    sign_land[cell] = 0
                    sign_total[cell] = 0
                land_vals = w64[land_mask]
                if land_vals.size:
                    elev_sum[cell] += float(land_vals.sum())
                    elev_cnt[cell] += int(land_vals.size)
                ocean_vals = w64[ocean_mask]
                if ocean_vals.size:
                    m = float(ocean_vals.min())
                    if m < bathy_min[cell]:
                        bathy_min[cell] = m
                    bathy_has[cell] = True
                sign_land[cell] += int((w64[valid] > 0).sum())
                sign_total[cell] += int(valid.sum())
                if bed_mode:
                    bed_overridden[cell] = True

    surface_dir = os.path.join(native_dir, "etopo15s_surface")
    bed_dir = os.path.join(native_dir, "etopo15s_bed")
    surface_tiles = etopo_tile_grid(surface_dir)
    log(f"ETOPO surface tiles: {len(surface_tiles)}")
    for path, _w, _n in surface_tiles:
        accumulate(path, bed_mode=False)
    bed_tiles = etopo_tile_grid(bed_dir) if os.path.isdir(bed_dir) else []
    log(f"ETOPO bed tiles: {len(bed_tiles)}")
    for path, _w, _n in bed_tiles:
        accumulate(path, bed_mode=True)
    log(f"bed-overridden 1-deg cells: {int(bed_overridden.sum())}")
    return {
        "elev_sum": elev_sum, "elev_cnt": elev_cnt,
        "bathy_min": bathy_min, "bathy_has": bathy_has,
        "sign_land": sign_land, "sign_total": sign_total,
        "bed_overridden": bed_overridden,
    }


# ---------------------------------------------------------------- POWER
def process_power(seed_dir):
    """Aggregate POWER CSVs to 1-deg means. Returns (sums, counts)."""
    import glob

    sums = np.zeros((len(POWER_PARAMS), len(POWER_MONTHS), NCELLS), dtype=np.float64)
    counts = np.zeros((len(POWER_PARAMS), len(POWER_MONTHS), NCELLS), dtype=np.int64)
    seen = set()
    files = sorted(glob.glob(os.path.join(seed_dir, "native", "power_clim", "*.csv")))
    log(f"POWER CSV files: {len(files)}")
    for path in files:
        param = None
        base = os.path.basename(path)
        # Match on "power_<param>_lat" (not just the param prefix):
        # "power_T2M_MAX_..." starts with "power_T2M_", so a bare
        # prefix match would misclassify T2M_MAX/T2M_MIN rows as T2M.
        for candidate in POWER_PARAMS:
            if base.startswith(f"power_{candidate}_lat"):
                param = candidate
                break
        if param is None:
            continue
        pi = POWER_PARAMS.index(param)
        with open(path, newline="", encoding="utf-8") as fh:
            # Skip the header block up to -END HEADER-, then the column row.
            found_header_end = False
            for line in fh:
                if line.strip() == "-END HEADER-":
                    found_header_end = True
                    break
            if not found_header_end:
                log(f"WARNING: no -END HEADER- in {base}; skipping")
                continue
            reader = csv.DictReader(fh)
            for row in reader:
                try:
                    lat = float(row["LAT"])
                    lon = float(row["LON"])
                except (KeyError, TypeError, ValueError):
                    continue
                key = (param, lat, lon)
                if key in seen:
                    continue
                seen.add(key)
                cell = cell_id_for(lat, lon)
                for mi, month in enumerate(POWER_MONTHS):
                    try:
                        v = float(row[month])
                    except (KeyError, TypeError, ValueError):
                        continue
                    if v == MISSING:
                        continue
                    sums[pi, mi, cell] += v
                    counts[pi, mi, cell] += 1
    log(f"POWER unique cell centres: {len(seen)}")
    return sums, counts


# ---------------------------------------------------------------- outputs
def build_outputs(seed_dir):
    ne_raster = rasterize_ne_mask(seed_dir)
    # 1-deg mask + coastline from 16 subcells per cell.
    mask = np.zeros(NCELLS, dtype=np.uint8)
    coastline = np.zeros(NCELLS, dtype=np.uint8)
    for lat_idx in range(NLAT):
        # NE rows run north-to-south; lat_idx runs south-to-north.
        ne_row0 = (NLAT - 1 - lat_idx) * 4
        for lon_idx in range(NLON):
            block = ne_raster[ne_row0:ne_row0 + 4, lon_idx * 4:lon_idx * 4 + 4]
            frac = float(block.mean())
            cell = lat_idx * NLON + lon_idx
            mask[cell] = 1 if frac >= 0.5 else 0
            coastline[cell] = 1 if 0.0 < frac < 1.0 else 0
    log(f"land cells: {int(mask.sum())} ({100.0 * mask.mean():.2f}%)")
    log(f"coastline cells: {int(coastline.sum())}")

    stats = process_etopo(seed_dir, ne_raster)
    elevation = []
    bathymetry = []
    for cell in range(NCELLS):
        if stats["elev_cnt"][cell] > 0:
            elevation.append(round(float(stats["elev_sum"][cell] / stats["elev_cnt"][cell]), 3))
        else:
            elevation.append(None)
        if stats["bathy_has"][cell]:
            bathymetry.append(round(float(stats["bathy_min"][cell]), 3))
        else:
            bathymetry.append(None)

    # ETOPO-sign mask mismatches (validation only).
    sign_mask = np.zeros(NCELLS, dtype=np.uint8)
    for cell in range(NCELLS):
        total = stats["sign_total"][cell]
        if total > 0 and stats["sign_land"][cell] / total >= 0.5:
            sign_mask[cell] = 1
    mismatch = [int(c) for c in range(NCELLS) if sign_mask[c] != mask[c]]
    log(f"mask vs ETOPO-sign mismatches: {len(mismatch)}")

    sums, counts = process_power(seed_dir)
    power = {}
    for pi, param in enumerate(POWER_PARAMS):
        power[param] = {}
        for mi, month in enumerate(POWER_MONTHS):
            vals = []
            for cell in range(NCELLS):
                if counts[pi, mi, cell] > 0:
                    vals.append(round(float(sums[pi, mi, cell] / counts[pi, mi, cell]), 2))
                else:
                    vals.append(None)
            power[param][month] = vals
    cells_with_data = int((counts.sum(axis=(0, 1)) > 0).sum())
    log(f"POWER 1-deg cells with any data: {cells_with_data}")

    derived_dir = os.path.join(seed_dir, "derived")
    os.makedirs(derived_dir, exist_ok=True)
    grid = {
        "mask": [int(v) for v in mask],
        "elevation": elevation,
        "bathymetry": bathymetry,
        "coastline": [int(v) for v in coastline],
        "seed_version": "earth-seed-v1",
    }
    with open(os.path.join(derived_dir, "grid_1deg.json"), "w", encoding="utf-8") as fh:
        json.dump(grid, fh)
    with open(os.path.join(derived_dir, "power_1deg.json"), "w", encoding="utf-8") as fh:
        json.dump({"parameters": POWER_PARAMS, "months": POWER_MONTHS,
                   "values": power}, fh)

    # Provenance: ACTUAL dates only — max file mtime per component.
    # Accepts a file (its own mtime) or a directory (max mtime under it).
    def component_date(subpath):
        if os.path.isfile(subpath):
            return datetime.datetime.fromtimestamp(
                os.path.getmtime(subpath)).date().isoformat()
        latest = 0.0
        for root, _dirs, files in os.walk(subpath):
            for name in files:
                try:
                    latest = max(latest, os.path.getmtime(os.path.join(root, name)))
                except OSError:
                    pass
        return datetime.datetime.fromtimestamp(latest).date().isoformat() if latest else None

    native_dir = os.path.join(seed_dir, "native")
    provenance = {
        "seed_version": "earth-seed-v1",
        "components": {
            "etopo_2022_bedrock": {
                "source": "NOAA NCEI ETOPO 2022 (15 arc-second global relief)",
                "url": "https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/",
                "version": "ETOPO 2022",
                "doi": "10.25921/fd45-gt74",
                "retrieval_date": component_date(os.path.join(native_dir, "etopo15s_surface")),
                "licence": "public domain (NOAA)",
                "native_resolution": "15 arc-seconds",
                "ingestion": {
                    "variant": "bedrock (surface tiles, bed tile overrides whole 1-deg cells it fully covers)",
                    "surface_tiles": len(etopo_tile_grid(os.path.join(native_dir, "etopo15s_surface"))),
                    "bed_tiles": len(etopo_tile_grid(os.path.join(native_dir, "etopo15s_bed"))),
                    "bed_overridden_cells": int(stats["bed_overridden"].sum()),
                    "elevation": "mean over land-classified ETOPO subcells (classification by containing 0.25-deg NE subcell)",
                    "bathymetry": "minimum over ocean-classified ETOPO subcells",
                    "rounding": "3 decimals",
                },
            },
            "natural_earth_10m": {
                "source": "Natural Earth 10m physical vectors (land + coastline)",
                "url": "https://www.naturalearthdata.com/",
                "version": "land 5.1.1, coastline 5.0.0-pre9 (from VERSION.txt at download)",
                "retrieval_date": component_date(os.path.join(native_dir, "ne_10m_land.zip")),
                "licence": "public domain",
                "native_resolution": "10m (vector)",
                "ingestion": {
                    "mask_raster_resolution": "0.25 degrees",
                    "mask_rule": "land iff >= 8 of 16 subcells land (fraction >= 0.5)",
                    "coastline_rule": "0 < land fraction < 1 (mixed cell)",
                    "rasterize_rule": "rasterio default centre rule",
                },
            },
            "nasa_power_climatology": {
                "source": "NASA POWER climatology, regional API",
                "url": "https://power.larc.nasa.gov/api/temporal/climatology/regional",
                "version": ("NASA/POWER Source Native Resolution Climatology in LST / "
                            "25-year Meteorological and Solar Monthly & Annual Climatologies "
                            "(January 2001 - December 2025) / MERRA-2 0.5 x 0.625 degree lat/lon region"),
                "retrieval_date": component_date(os.path.join(native_dir, "power_clim")),
                "licence": "free access (NASA POWER)",
                "native_resolution": "0.5 degrees latitude x 0.625 degrees longitude (MERRA-2)",
                "role": "VALIDATION ONLY — never initialisation input (Q-B-4 exception not invoked)",
                "ingestion": {
                    "parameters": list(POWER_PARAMS),
                    "aggregation": "mean over POWER cell centres falling in the 1-deg cell",
                    "missing_value": "-999 excluded; null if all missing",
                    "dedup": "by (parameter, LAT, LON), first wins across band-edge boxes",
                    "note": ("POWER emits an equator grid point as LAT=-1.79e-13 "
                             "(floating-point artifact for 0.0); treated as a distinct "
                             "centre, so equator 1-deg cells hold up to 6 centres"),
                },
            },
        },
        "fallback_recorded": "GEBCO 2024 (public domain, attribution required) — recorded fallback, not used",
        "rejected": "WorldClim (non-commercial/no-redistribution terms); GSHHG (LGPL data terms)",
    }
    with open(os.path.join(seed_dir, "provenance.json"), "w", encoding="utf-8") as fh:
        json.dump(provenance, fh, indent=2)

    validation = {
        "mask_mismatch_cell_ids": mismatch,
        "mask_mismatch_count": len(mismatch),
        "elevation_aggregation_check": {
            "method": ("stored land-mean must equal native mean over land subcells to rounding; "
                       "sample cells recomputed independently by validate.py step (see below)"),
            "status": "pending-sample-recompute",
        },
        "climate_baseline_record": {
            "file": "derived/power_1deg.json",
            "parameters": list(POWER_PARAMS),
            "months": list(POWER_MONTHS),
            "cells_with_any_data": cells_with_data,
            "role": "VALIDATION ONLY",
        },
        "land_cells": int(mask.sum()),
        "coastline_cells": int(coastline.sum()),
    }
    with open(os.path.join(seed_dir, "validation.json"), "w", encoding="utf-8") as fh:
        json.dump(validation, fh, indent=2)
    log("wrote derived/grid_1deg.json, derived/power_1deg.json, provenance.json, validation.json")
    return {"mismatch": mismatch, "land_cells": int(mask.sum())}


def _find_tile(native_dir, subdir, tile_west, tile_north):
    """Find a tile file by its georeferenced west/north edges."""
    import rasterio

    for name in sorted(os.listdir(os.path.join(native_dir, subdir))):
        if not name.endswith(".tif"):
            continue
        with rasterio.open(os.path.join(native_dir, subdir, name)) as src:
            if int(round(src.transform.c)) == tile_west and int(round(src.transform.f)) == tile_north:
                return name
    return None


def validate_samples(seed_dir, sample_cells):
    """Recompute sample cells from tile files by an independent path
    (direct window reads + manual masked mean) and compare to stored
    values within rounding (0.001). Bedrock construction is
    replicated: a bed tile covering the cell's 15-deg tile supplies
    the values, else the surface tile. Updates validation.json."""
    import rasterio

    native_dir = os.path.join(seed_dir, "native")
    with open(os.path.join(seed_dir, "derived", "grid_1deg.json"), encoding="utf-8") as fh:
        grid = json.load(fh)
    ne_raster = rasterize_ne_mask(seed_dir)
    results = []
    for cell in sample_cells:
        lat_idx, lon_idx = divmod(cell, NLON)
        # Find the surface tile covering this cell: tile west = floor(lon/15)*15.
        lon_left = -180 + lon_idx
        lat_top = lat_idx - 89  # band top edge: lat_idx 130 -> 41
        tile_west = int(math.floor(lon_left / 15.0) * 15)
        tile_north = int(math.ceil(lat_top / 15.0) * 15)
        # Bedrock rule: bed tile wins where it covers the tile.
        bed_name = _find_tile(native_dir, "etopo15s_bed", tile_west, tile_north)
        if bed_name is not None:
            tile_dir, tile_name, source = "etopo15s_bed", bed_name, "bed"
        else:
            tile_name = _find_tile(native_dir, "etopo15s_surface", tile_west, tile_north)
            assert tile_name, f"no surface tile for cell {cell}"
            tile_dir, source = "etopo15s_surface", "surface"
        with rasterio.open(os.path.join(native_dir, tile_dir, tile_name)) as src:
            arr = src.read(1)
            nodata = src.nodata
        ci = (tile_north - lat_top)
        cj = (lon_left - tile_west)
        window = arr[ci * 240:(ci + 1) * 240, cj * 240:(cj + 1) * 240]
        ne_row0 = (NLAT - 1 - lat_idx) * 4
        ne_block = ne_raster[ne_row0:ne_row0 + 4, lon_idx * 4:lon_idx * 4 + 4]
        land15 = np.repeat(np.repeat(ne_block, 60, axis=0), 60, axis=1).astype(bool)
        w64 = window.astype(np.float64)
        valid = np.ones(window.shape, dtype=bool) if nodata is None else (window != nodata)
        land_vals = w64[land15 & valid]
        ocean_vals = w64[(~land15) & valid]
        # Same formula as ingest (sum/count, float64) so equality is exact.
        recomputed_elev = round(float(land_vals.sum()) / land_vals.size, 3) if land_vals.size else None
        recomputed_bathy = round(float(ocean_vals.min()), 3) if ocean_vals.size else None
        results.append({
            "cell_id": cell,
            "tile_source": source,
            "stored_elevation": grid["elevation"][cell],
            "recomputed_elevation": recomputed_elev,
            "stored_bathymetry": grid["bathymetry"][cell],
            "recomputed_bathymetry": recomputed_bathy,
            "match": (grid["elevation"][cell] == recomputed_elev
                      and grid["bathymetry"][cell] == recomputed_bathy),
        })
    with open(os.path.join(seed_dir, "validation.json"), encoding="utf-8") as fh:
        validation = json.load(fh)
    validation["elevation_aggregation_check"] = {
        "method": "independent recomputation from surface tile files (direct window reads, manual masked mean/min)",
        "samples": results,
        "all_match": all(r["match"] for r in results),
        "status": "pass" if all(r["match"] for r in results) else "FAIL",
    }
    with open(os.path.join(seed_dir, "validation.json"), "w", encoding="utf-8") as fh:
        json.dump(validation, fh, indent=2)
    log(f"sample validation: {sum(r['match'] for r in results)}/{len(results)} match")
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed-dir", default=os.path.expanduser("~/workspace/earth-seed-v1"))
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    if args.validate_only:
        # Sample cells: one land-heavy, one ocean, one coastline-ish,
        # one polar, one equatorial — chosen by cell id after ingest.
        samples = [cell_id_for(40.7, -74.0), cell_id_for(0.0, -150.0),
                   cell_id_for(51.5, -0.1), cell_id_for(-80.0, 0.0),
                   cell_id_for(0.0, 0.0)]
        results = validate_samples(args.seed_dir, samples)
        sys.exit(0 if all(r["match"] for r in results) else 1)
    build_outputs(args.seed_dir)


if __name__ == "__main__":
    main()
