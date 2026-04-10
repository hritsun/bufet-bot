import logging
import httpx
from config import BUFET_BASE_URL

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15",
    "Accept": "application/json",
    "Referer": f"{BUFET_BASE_URL}/",
    "X-Requested-With": "XMLHttpRequest",
}

_MAX_RETRIES = 5
_BACKOFF_BASE = 1
_BACKOFF_MAX = 60


class UnauthorizedError(Exception):
    pass


class BufetAPIError(Exception):
    pass


async def fetch_orders(
    bufet_session: str,
    xsrf_token: str | None,
    client: httpx.AsyncClient | None = None,
) -> list[dict]:
    cookies = {"bufet_session": bufet_session}
    if xsrf_token:
        cookies["XSRF-TOKEN"] = xsrf_token

    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(timeout=30)

    try:
        return await _fetch_with_retry(client, cookies)
    finally:
        if own_client:
            await client.aclose()


async def _fetch_with_retry(
    client: httpx.AsyncClient, cookies: dict
) -> list[dict]:
    import asyncio

    delay = _BACKOFF_BASE
    for attempt in range(_MAX_RETRIES):
        try:
            resp = await client.get(
                f"{BUFET_BASE_URL}/history/update/orders",
                headers=_HEADERS,
                cookies=cookies,
            )

            if resp.status_code in (401, 403):
                raise UnauthorizedError(
                    f"Bufet API returned {resp.status_code}"
                )

            if resp.status_code == 429 or resp.status_code >= 500:
                if attempt < _MAX_RETRIES - 1:
                    logger.warning(
                        "Bufet API %d, retry %d in %.1fs",
                        resp.status_code,
                        attempt + 1,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    delay = min(delay * 2, _BACKOFF_MAX)
                    continue
                resp.raise_for_status()

            resp.raise_for_status()
            data = resp.json()
            return data.get("orders", [])

        except (httpx.TimeoutException, httpx.ConnectError) as e:
            if attempt < _MAX_RETRIES - 1:
                logger.warning(
                    "Bufet API network error, retry %d in %.1fs: %s",
                    attempt + 1,
                    delay,
                    e,
                )
                await asyncio.sleep(delay)
                delay = min(delay * 2, _BACKOFF_MAX)
            else:
                raise BufetAPIError(f"Failed after {_MAX_RETRIES} retries: {e}") from e

    return []


async def download_image(url: str) -> bytes | None:
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                return resp.content
    except Exception as e:
        logger.warning("Failed to download image %s: %s", url, e)
    return None
