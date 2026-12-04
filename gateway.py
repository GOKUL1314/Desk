import sys
from contextlib import asynccontextmanager
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR / "AskPG"))
sys.path.insert(0, str(BASE_DIR / "Data_Extractor"))

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from askpg_app.main import app as askpg_app
from extractor_app.main import app as extractor_app


@asynccontextmanager
async def lifespan(_):
    # mounted apps don't run their own startup/shutdown, so run them here
    async with extractor_app.router.lifespan_context(extractor_app):
        async with askpg_app.router.lifespan_context(askpg_app):
            yield


app = FastAPI(lifespan=lifespan)


@app.get("/", include_in_schema=False)
async def root_redirect() -> RedirectResponse:
    return RedirectResponse(url="/askpg/")


app.mount("/askpg", askpg_app)
app.mount("/data-extractor", extractor_app)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)