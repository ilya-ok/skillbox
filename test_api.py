import json
from io import BytesIO
from ssl import SSLError
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import pytest

import api

RATES = {"JPY": {"NumCode": "392", "Nominal": 100, "Value": 60.0}}


def test_fetch_rates_success():
    response = BytesIO(json.dumps({"success": True, "Valute": RATES}).encode())
    with patch.object(api, "urlopen", return_value=response) as urlopen:
        assert api.fetch_rates() == RATES
    urlopen.assert_called_once_with(api.API_URL, timeout=10)


def test_fetch_rates_success_without_success_field():
    response = BytesIO(json.dumps({"Date": "2026-01-01", "Valute": RATES}).encode())
    with patch.object(api, "urlopen", return_value=response):
        assert api.fetch_rates() == RATES


def test_fetch_rates_http_error():
    error = HTTPError(api.API_URL, 503, "Service Unavailable", None, None)
    with patch.object(api, "urlopen", side_effect=error):
        with pytest.raises(HTTPError) as caught:
            api.fetch_rates()
    assert caught.value.code == 503


def test_fetch_rates_connection_error():
    reason = ConnectionRefusedError("connection refused")
    with patch.object(api, "urlopen", side_effect=URLError(reason)):
        with pytest.raises(URLError) as caught:
            api.fetch_rates()
    assert caught.value.reason is reason


def test_fetch_rates_timeout_error():
    with patch.object(api, "urlopen", side_effect=TimeoutError("timed out")):
        with pytest.raises(TimeoutError, match="timed out"):
            api.fetch_rates()


def test_fetch_rates_empty_valute():
    with patch.object(api, "urlopen", return_value=BytesIO(b'{"Valute": {}}')):
        assert api.fetch_rates() == {}


def test_fetch_rates_malformed_json():
    with patch.object(api, "urlopen", return_value=BytesIO(b'{"Valute":')):
        with pytest.raises(json.JSONDecodeError):
            api.fetch_rates()


def test_fetch_rates_ssl_error():
    reason = SSLError("certificate error")
    with patch.object(api, "urlopen", side_effect=URLError(reason)):
        with pytest.raises(URLError) as caught:
            api.fetch_rates()
    assert caught.value.reason is reason
