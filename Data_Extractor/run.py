"""Single unified Uvicorn entry point for the Event Extractor & Enricher application."""

import uvicorn

from extractor_app.config import HOST, PORT

if __name__ == "__main__":
    uvicorn.run("extractor_app.main:app", host=HOST, port=PORT, reload=False)
