import asyncio
import signal
from contextlib import suppress
from pathlib import Path

from rembly.config import get_settings
from rembly.database import create_mongo_client

HEALTH_FILE = Path("/tmp/rembly-worker-ready")


async def run() -> None:
    settings = get_settings()
    client = create_mongo_client(settings)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, stop.set)

    try:
        while not stop.is_set():
            await client.admin.command("ping")
            await asyncio.to_thread(HEALTH_FILE.touch)
            with suppress(TimeoutError):
                await asyncio.wait_for(stop.wait(), timeout=settings.job_poll_seconds)
    finally:
        await asyncio.to_thread(HEALTH_FILE.unlink, missing_ok=True)
        await client.close()


if __name__ == "__main__":
    asyncio.run(run())
