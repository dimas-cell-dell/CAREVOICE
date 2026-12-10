from urllib.request import Request, urlopen

from app.config import Settings


def main() -> None:
    settings = Settings()  # type: ignore[call-arg]
    request = Request(
        "http://127.0.0.1:8000/ai/v1/health",
        headers={"X-AI-Service-Key": settings.ai_service_key.get_secret_value()},
    )
    with urlopen(request, timeout=3) as response:
        if response.status != 200:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
