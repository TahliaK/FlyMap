# FlyMap

A small Tkinter desktop app that turns a CSV or TSV report export into an interactive Plotly density map. It uses latitude/longitude columns from the source file when available, or geocodes an address column with the selected service.

## Run it

```sh
python -m pip install -r requirements.txt
python ui.py
```

You can select a CSV file, which it will do its best to interpret with a severity column, date, address or latitude/longitude. This uses either OpenStreetMap or MapBox to generate a heatmap of your pest reports.

You can also add the text-file-formatted Australian Bureau of Meteorology weather station reports to add wind, temperature, etc. to your heatmap.

## Coordinate lookup

Option 1 is Nominatim. Put in any nominatim URL. It is against TOS for nominatim URL to auto-fill to the public openstreetmap nominatim URL, but you can use that if you want, you just need to manually enter it.

Nominatim requests are made sequentially with a 1.1 second minimum gap and repeated addresses are cached during a run. The country is passed as a country-code filter and the state/region is included in the query and checked against returned results. TLS verification uses the `certifi` CA bundle. If your approved endpoint uses a private CA, set `SSL_CERT_FILE` to that CA bundle path before launching the app.

Option 2 is mapbox. Put in your API KEY for mapbox to run it. 

Mapbox uses its forward geocoding v6 endpoint with a country filter; state/region is included in the query and checked against results. Temporary results are neither cached nor written to disk. Mapbox requires geocoding results to be used with a Mapbox map, so the app blocks the OpenStreetMap style for Mapbox-geocoded previews. The map uses a higher contrast heat layer and outlined report markers for readability.
