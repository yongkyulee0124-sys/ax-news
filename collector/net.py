"""HTTP 호출 (표준 라이브러리). 실패해도 전체 수집이 멈추지 않도록 예외를 호출부에서 처리한다."""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

UA = os.environ.get("AX_USER_AGENT", "ax-daily-apps/1.0 (+https://github.com)")
TIMEOUT = float(os.environ.get("AX_HTTP_TIMEOUT", "20"))

# 테스트에서 바꿔 끼울 수 있는 훅: (url, data, headers) -> bytes
_override = None


def set_override(fn):
    global _override
    _override = fn


def get(url: str, headers: dict | None = None, data: bytes | None = None,
        retries: int = 2, method: str | None = None) -> bytes:
    hdrs = {"User-Agent": UA, "Accept": "*/*"}
    if headers:
        hdrs.update(headers)
    if _override is not None:
        return _override(url, data, hdrs)
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (400, 401, 403, 404, 410):
                break
        except Exception as e:  # noqa: BLE001
            last = e
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"GET 실패 {url[:120]}: {last}")


def get_json(url: str, headers: dict | None = None, **kw):
    h = {"Accept": "application/json"}
    if headers:
        h.update(headers)
    return json.loads(get(url, headers=h, **kw).decode("utf-8", "replace"))
