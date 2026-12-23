"""Apify Store Actor entrypoint for AccessGuard (pay-per-event / dataset output)."""

from __future__ import annotations

import asyncio
from typing import Any

from .scanner_web import scan_url


async def main() -> None:
    from apify import Actor  # imported lazily so core package stays lightweight

    async with Actor:
        actor_input: dict[str, Any] = await Actor.get_input() or {}
        urls: list[str] = list(actor_input.get("urls") or [])
        lang: str = str(actor_input.get("lang") or "en")
        brand_name: str | None = actor_input.get("brandName") or None

        if not urls:
            Actor.log.warning("No URLs provided in input['urls'].")
            return

        for raw_url in urls[:50]:
            try:
                report = await asyncio.to_thread(
                    scan_url,
                    str(raw_url),
                    lang=lang,
                    brand_name=brand_name,
                )
                await Actor.push_data(report.to_dict())
                Actor.log.info(f"Audited {raw_url}: score={report.score}/100 ({len(report.issues)} issues)")
            except Exception as exc:
                await Actor.push_data(
                    {
                        "target": str(raw_url),
                        "status": "error",
                        "error": str(exc),
                    }
                )
                Actor.log.warning(f"Failed to audit {raw_url}: {exc}")


if __name__ == "__main__":
    asyncio.run(main())
