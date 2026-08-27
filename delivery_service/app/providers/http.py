import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import httpx

from .errors import ProviderError


async def post_with_retries(
    request: Callable[[httpx.AsyncClient], Awaitable[httpx.Response]],
    timeout: float,
    max_retries: int,
) -> dict[str, Any]:
    for attempt in range(max_retries + 1):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await request(client)
        except httpx.HTTPError as exc:
            if attempt >= max_retries:
                raise ProviderError("provider request failed", retryable=True) from exc
            await asyncio.sleep(min(0.25 * (attempt + 1), 1.0))
            continue

        if response.status_code == 429 or response.status_code >= 500:
            if attempt < max_retries:
                retry_after = response.headers.get("Retry-After", "0")
                try:
                    delay = min(float(retry_after), 1.0)
                except ValueError:
                    delay = 0.25 * (attempt + 1)
                await asyncio.sleep(max(delay, 0.0))
                continue

        if response.status_code >= 400:
            raise ProviderError(
                f"provider rejected request with status {response.status_code}"
            )
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError("provider returned invalid JSON") from exc

    raise ProviderError("provider request failed", retryable=True)
