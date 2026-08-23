import uvicorn

from chronicle_engine.api import create_app
from chronicle_engine.config import get_settings


app = create_app()


def run() -> None:
    settings = get_settings()
    uvicorn.run(
        "chronicle_engine.main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
    )


if __name__ == "__main__":
    run()
