import logging

import uvicorn

from .config import AppConfig

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(name)s %(levelname)s %(message)s",
)


def main() -> None:
    """Entry point for the DLAI application.

    Reads configuration from :class:`~dlai.config.AppConfig` and starts the
    uvicorn ASGI server hosting the FastAPI application.
    """
    config = AppConfig()
    uvicorn.run(
        "dlai.server:app",
        host=config.host,
        port=config.port,
        reload=False,
        ws_ping_interval=20,
        ws_ping_timeout=20,
    )


if __name__ == "__main__":
    main()
