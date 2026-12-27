"""Address-to-coordinate lookup using Nominatim or Mapbox."""

from __future__ import annotations

import json
import os
import ssl
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


class LocationGenerator:
    """Geocode addresses through a selected service and prepare map rows.

    Nominatim requires an explicitly configured, self-hosted or otherwise
    approved domain. Mapbox lookups use temporary results and are not cached.
    """

    def __init__(
        self,
        method: str,
        *,
        nominatim_domain: str = "",
        mapbox_access_token: str = "",
        user_agent: str = "flymap-local-geocoder/0.1",
        min_delay_seconds: float = 1.1,
        timeout: int = 10,
    ) -> None:
        self.method = method.strip().lower()
        self.timeout = timeout
        self._cache: dict[str, tuple[float, float] | None] = {}
        self._geocode_limited = None

        if self.method == "nominatim":
            if not nominatim_domain.strip():
                raise ValueError("Enter the domain of a self-hosted or otherwise approved Nominatim endpoint.")
            #if nominatim_domain.strip().lower() in {"nominatim.openstreetmap.org", "nominatim.openstreetmap.org/"}:
            #    raise ValueError("The public Nominatim endpoint cannot be used by this generic geocoding app. Configure an approved endpoint.")
            if min_delay_seconds < 1.1:
                raise ValueError("The Nominatim request delay must be at least 1.1 seconds.")
            try:
                import certifi
                from geopy.extra.rate_limiter import RateLimiter
                from geopy.geocoders import Nominatim
            except ImportError as exc:
                raise RuntimeError("geopy and certifi are required. Run: pip install -r requirements.txt") from exc
            ca_bundle = os.environ.get("SSL_CERT_FILE") or certifi.where()
            ssl_context = ssl.create_default_context(cafile=ca_bundle)
            geolocator = Nominatim(
                domain=nominatim_domain.strip(),
                scheme="https",
                user_agent=user_agent,
                timeout=timeout,
                ssl_context=ssl_context,
            )
            self._geocode_limited = RateLimiter(
                geolocator.geocode,
                min_delay_seconds=min_delay_seconds,
                max_retries=1,
                error_wait_seconds=min_delay_seconds,
                swallow_exceptions=False,
            )
        elif self.method == "mapbox":
            if not mapbox_access_token.strip():
                raise ValueError("Enter a Mapbox access token to geocode addresses with Mapbox.")
            self.mapbox_access_token = mapbox_access_token.strip()
        else:
            raise ValueError("Geocoding method must be Nominatim or Mapbox.")

    def geocode(self, address: str) -> tuple[float, float] | None:
        """Return ``(latitude, longitude)`` or ``None`` if no result is found."""
        query = (address or "").strip()
        if not query:
            return None
        if self.method == "mapbox":
            return self._geocode_mapbox(query)
        cache_key = query.casefold()
        if cache_key not in self._cache:
            location = self._geocode_limited(query)
            coordinates = None if location is None else (float(location.latitude), float(location.longitude))
            self._cache[cache_key] = coordinates
        return self._cache[cache_key]

    def _geocode_mapbox(self, query: str) -> tuple[float, float] | None:
        # v6 uses GeoJSON [longitude, latitude] ordering. Explicitly request
        # temporary results and do not memoize them in this class.
        parameters = urlencode({
            "q": query,
            "limit": 1,
            "autocomplete": "false",
            "permanent": "false",
            "access_token": self.mapbox_access_token,
        })
        url = f"https://api.mapbox.com/search/geocode/v6/forward?{parameters}"
        try:
            with urlopen(url, timeout=self.timeout) as response:
                payload = json.load(response)
        except (HTTPError, URLError, TimeoutError) as exc:
            raise RuntimeError(f"Mapbox geocoding request failed: {exc}") from exc
        features = payload.get("features", [])
        if not features:
            return None
        longitude, latitude = features[0]["geometry"]["coordinates"][:2]
        return float(latitude), float(longitude)

    def generate(
        self,
        rows: list[dict[str, Any]],
        address_column: str,
        severity_column: str | None = None,
    ) -> list[dict[str, str]]:
        """Return map-ready rows for resolved addresses, omitting source PII."""
        if not rows:
            raise ValueError("There are no input rows to geocode.")
        if address_column not in rows[0]:
            raise ValueError(f"Unknown address column: {address_column}")
        if severity_column and severity_column not in rows[0]:
            raise ValueError(f"Unknown severity column: {severity_column}")

        from data import DataHandler

        result = []
        for source_index, source_row in enumerate(rows, start=1):
            coordinates = self.geocode(str(source_row.get(address_column, "")))
            if coordinates is None:
                continue
            latitude, longitude = coordinates
            severity = (
                f"{DataHandler._numeric_severity(str(source_row.get(severity_column, '1'))):g}"
                if severity_column else "1"
            )
            result.append({
                "record_id": f"GEO-{source_index:05d}",
                "latitude": f"{latitude:.6f}",
                "longitude": f"{longitude:.6f}",
                "coordinate_type": self.method,
                "severity": severity,
            })
        if not result:
            raise ValueError("No addresses could be geocoded. Check the address values and selected service.")
        return result
