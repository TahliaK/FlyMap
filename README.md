# FlyMap

A small Tkinter desktop app that turns a CSV or TSV report export into an interactive Plotly density map. The first iteration uses invented coordinates around Perth; address geocoding will be added later.

## Run it

```sh
python -m pip install -r requirements.txt
python flymap.py
```

Choose a CSV/TSV export, select the severity column, then choose **Create synthetic dataset and open map**. The app writes `output/perth_demo.csv` and `output/perth_heatmap.html`.

The input reader supports UTF-8 and UTF-16 files with comma or tab delimiters. For privacy, the generated demo CSV contains only a generated record ID, the selected severity value, invented latitude/longitude, and a coordinate-type label. It does not copy names, addresses, phone numbers, email addresses, or free text.

## Code layout

- `file.py` (`FileHandler`) owns project paths and CSV output.
- `data.py` (`DataHandler`) reads reports and prepares privacy-safe synthetic map records.
- `plotter.py` (`HeatmapGenerator`) creates the Plotly heatmap HTML.
- `flymap.py` (`FlyMapApp`) contains the Tkinter interface and coordinates those classes.

## Demo coordinates

The synthetic points are generated deterministically around Perth, Fremantle, Joondalup, Armadale, and nearby eastern suburbs. They are illustrative and do not correspond to the source addresses. The heatmap uses severity as its weight; when a value has no number, it defaults to 1.
