# FlyMap

A small Tkinter desktop app that turns a CSV or TSV report export into an interactive Plotly density map. It uses latitude/longitude columns from the source file when available, or geocodes an address column with the selected service.

## Run it

```sh
python -m pip install -r requirements.txt
python flymap.py
```

Choose a CSV/TSV export, select the severity column, then select existing coordinate columns or an address column and its geocoding service. Existing coordinate columns are written to `output/map_data.csv` and `output/perth_heatmap.html`. Each saved Nominatim run gets timestamped CSV and HTML filenames. Mapbox address results are temporary: the map preview is served from memory on localhost with cache-prevention headers, and coordinates are not written to either file.

The GUI shows only the location controls for the selected source. Address lookup includes state/region and country selectors, defaulting to Western Australia and Australia. Choosing Nominatim shows its domain and 1.1 second request-delay note; choosing Mapbox shows its token and temporary-preview information. Mapbox address lookup filters the style list to Mapbox styles. Coordinate and Nominatim flows can use OpenStreetMap or a Mapbox style. The token is also shown when a Mapbox basemap is selected because that style requires it.

The optional date range filters source rows before coordinate extraction or address lookup. Choose the date column, then enter an inclusive start and/or end date in `YYYY-MM-DD` format. With address lookup selected, only rows in that date range are sent to the geocoder. When a date column is selected, point hover labels show that report date and severity. If either date bound is set, the FROM and TO bounds are included in the map title.

Processing status shows entries processed and remaining. Nominatim displays a minimum wait estimate based on the number of distinct addresses in the selected date range; network response time is additional. Nominatim maps are saved to local files for faster later display. Mapbox geocoded previews are memory-only and their coordinates are not saved.

Choose OpenStreetMap or a Mapbox style in the GUI. Mapbox styles require an access token. Enter it in the token field and select **Save settings** to reuse it on future launches. It is saved in the ignored local `settings.json` file and embedded in Mapbox HTML output, where it is visible to the browser. Use a public Mapbox token with appropriate URL and scope restrictions; do not use a secret server token.

The input reader supports UTF-8 and UTF-16 files with comma or tab delimiters. The map CSV contains a generated record ID, severity, latitude, longitude, and coordinate source. It does not copy names, addresses, phone numbers, email addresses, or free text.

## Code layout

- `file.py` (`FileHandler`) owns project paths and CSV output.
- `data.py` (`DataHandler`) reads reports and extracts existing coordinate columns.
- `location.py` (`LocationGenerator`) geocodes addresses with Mapbox or a configured Nominatim endpoint.
- `preview.py` (`MemoryMapPreview`) serves temporary Mapbox previews from RAM on loopback.
- `settings.json` stores the locally saved Mapbox access token and is excluded from version control.
- `plotter.py` (`HeatmapGenerator`) creates the Plotly heatmap HTML.
- `flymap.py` (`FlyMapApp`) contains the Tkinter interface and coordinates those classes.

`LocationGenerator` uses geopy's synchronous `RateLimiter` with a minimum 1.1 second gap between Nominatim requests. It caches repeated addresses within the generator instance. A Nominatim domain must be supplied explicitly; address data is not sent to a public service by default. The public Nominatim endpoint's current policy restricts generic geocoding tools produced by AI coding platforms, so configure a self-hosted or otherwise approved endpoint.

## Coordinate lookup

Nominatim requests are made sequentially with a 1.1 second minimum gap and repeated addresses are cached during a run. The country is passed as a country-code filter and the state/region is included in the query and checked against returned results. TLS verification uses the `certifi` CA bundle. If your approved endpoint uses a private CA, set `SSL_CERT_FILE` to that CA bundle path before launching the app. Enter a self-hosted or otherwise approved Nominatim domain; the public Nominatim endpoint is not enabled for this generic app. Mapbox uses its forward geocoding v6 endpoint with a country filter; state/region is included in the query and checked against results. Temporary results are neither cached nor written to disk. Mapbox requires geocoding results to be used with a Mapbox map, so the app blocks the OpenStreetMap style for Mapbox-geocoded previews. The map uses a higher contrast heat layer and outlined report markers for readability.
