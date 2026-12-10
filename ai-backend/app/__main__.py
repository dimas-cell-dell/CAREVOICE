import uvicorn

from app.config import Settings
from app.main import create_app


def main() -> None:
    settings = Settings()  # type: ignore[call-arg]
    uvicorn.run(
        create_app(settings),
        host="127.0.0.1",
        port=settings.api_host_port,
        access_log=False,
        ws_max_size=64 * 1024,
    )


if __name__ == "__main__":
    main()
