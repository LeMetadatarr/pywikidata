"""An API error reply is not kept in the disk cache."""
import io
import json

import pytest
import requests
from urllib3 import HTTPResponse

from pywikidata import transport


@pytest.mark.parametrize("body, sends", [
    ({"error": {"code": "maxlag"}}, 2), ({"search": []}, 1)])
def test_only_a_good_reply_is_cached(monkeypatch, tmp_path, body, sends):
    sent = []

    def send(self, request, **kwargs):
        sent.append(request.url)
        raw = HTTPResponse(body=io.BytesIO(json.dumps(body).encode()), status=200,
                           preload_content=False)
        return self.build_response(request, raw)

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    adapter = transport.CachingRateLimitedAdapter(
        transport.HostRateLimiter(), transport.DiskCache(tmp_path, None))
    session = requests.Session()
    session.mount("https://", adapter)
    for _ in range(2):
        assert session.get("https://wikidata.invalid/w/api.php").json() == body
    assert len(sent) == sends
