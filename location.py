"""Address-to-coordinate lookup using Nominatim or Mapbox."""

from __future__ import annotations

import json
import os
import ssl
from collections.abc import Callable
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
        state: str = "",
        country: str = "Australia",
        country_code: str = "AU",
        user_agent: str = "flymap-local-geocoder/0.1",
        min_delay_seconds: float = 1.1,
        timeout: int = 10,
    ) -> None:
        self.method = method.strip().lower()
        self.timeout = timeout
        self.state = state.strip()
        self.country = country.strip()
        self.country_code = country_code.strip().upper()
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
                from geopy.extra.rate_limiter import RateLimiter
                from geopy.geocoders import Nominatim
            except ImportError as exc:
                raise RuntimeError("geopy is required. Run: pip install -r requirements.txt") from exc
            geolocator = Nominatim(
                domain=nominatim_domain.strip(),
                scheme="https",
                user_agent=user_agent,
                timeout=timeout,
                ssl_context=self._ssl_context(),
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

    @staticmethod
    def _query_with_region(address: str, state: str, country: str) -> str:
        parts = [address.strip()]
        for region in (state, country):
            if region and region.casefold() not in address.casefold():
                parts.append(region)
        return ", ".join(parts)

    def geocode(self, address: str) -> tuple[float, float] | None:
        """Return ``(latitude, longitude)`` or ``None`` if no result is found."""
        query = (address or "").strip()
        if not query:
            return None
        search_query = self._query_with_region(query, self.state, self.country)
        if self.method == "mapbox":
            return self._geocode_mapbox(search_query)
        cache_key = search_query.casefold()
        if cache_key not in self._cache:
            location = self._geocode_limited(
                search_query,
                addressdetails=True,
                country_codes=self.country_code.lower() if self.country_code else None,
            )
            coordinates = None if location is None else self._coordinates_if_region_matches(
                float(location.latitude),
                float(location.longitude),
                (location.raw or {}).get("address", {}).get("state", ""),
                (location.raw or {}).get("address", {}).get("country_code", ""),
            )
            self._cache[cache_key] = coordinates
        return self._cache[cache_key]

    def _coordinates_if_region_matches(
        self, latitude: float, longitude: float, result_state: str, result_country_code: str
    ) -> tuple[float, float] | None:
        if self.state and result_state and result_state.casefold() != self.state.casefold():
            return None
        if self.country_code and result_country_code and result_country_code.casefold() != self.country_code.casefold():
            return None
        return latitude, longitude

    def _geocode_mapbox(self, query: str) -> tuple[float, float] | None:
        # v6 uses GeoJSON [longitude, latitude] ordering. Explicitly request
        # temporary results and do not memoize them in this class.
        parameters = urlencode({
            "q": query,
            "limit": 1,
            "autocomplete": "false",
            "permanent": "false",
            "country": self.country_code.lower(),
            "access_token": self.mapbox_access_token,
        })
        url = f"https://api.mapbox.com/search/geocode/v6/forward?{parameters}"
        try:
            with urlopen(url, timeout=self.timeout, context=self._ssl_context()) as response:
                payload = json.load(response)
        except (HTTPError, URLError, TimeoutError) as exc:
            raise RuntimeError(f"Mapbox geocoding request failed: {exc}") from exc
        features = payload.get("features", [])
        if not features:
            return None
        feature = features[0]
        context = feature.get("properties", {}).get("context", {})
        result_state = context.get("region", {}).get("name", "")
        result_country_code = context.get("country", {}).get("country_code", "")
        if self.state and result_state and result_state.casefold() != self.state.casefold():
            return None
        if self.country_code and result_country_code and result_country_code.casefold() != self.country_code.casefold():
            return None
        longitude, latitude = feature["geometry"]["coordinates"][:2]
        return float(latitude), float(longitude)

    @staticmethod
    def _ssl_context() -> ssl.SSLContext:
        try:
            import certifi
        except ImportError as exc:
            raise RuntimeError("certifi is required for verified HTTPS. Run: pip install -r requirements.txt") from exc
        ca_bundle = os.environ.get("SSL_CERT_FILE") or certifi.where()
        return ssl.create_default_context(cafile=ca_bundle)

    def generate(
        self,
        rows: list[dict[str, Any]],
        address_column: str,
        severity_column: str | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
        date_column: str | None = None,
    ) -> list[dict[str, str]]:
        """Return map-ready rows for resolved addresses, omitting source PII."""
        if not rows:
            raise ValueError("There are no input rows to geocode.")
        if address_column not in rows[0]:
            raise ValueError(f"Unknown address column: {address_column}")
        if severity_column and severity_column not in rows[0]:
            raise ValueError(f"Unknown severity column: {severity_column}")
        if date_column and date_column not in rows[0]:
            raise ValueError(f"Unknown date column: {date_column}")

        from data import DataHandler

        result = []
        total = len(rows)
        for source_index, source_row in enumerate(rows, start=1):
            coordinates = self.geocode(str(source_row.get(address_column, "")))
            if coordinates is not None:
                latitude, longitude = coordinates
                severity = (
                    f"{DataHandler._numeric_severity(str(source_row.get(severity_column, '1'))):g}"
                    if severity_column else "1"
                )
                result_row = {
                    "record_id": f"GEO-{source_index:05d}",
                    "latitude": f"{latitude:.6f}",
                    "longitude": f"{longitude:.6f}",
                    "coordinate_type": self.method,
                    "severity": severity,
                }
                if date_column:
                    result_row["report_date"] = DataHandler._display_date(str(source_row.get(date_column, "")))
                result.append(result_row)
            if progress_callback:
                progress_callback(source_index, total)
        if not result:
            raise ValueError("No addresses could be geocoded. Check the address values and selected service.")
        return result
