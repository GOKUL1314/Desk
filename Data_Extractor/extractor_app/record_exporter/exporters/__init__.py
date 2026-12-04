"""Exporter factory for Excel, CSV, JSON, and PDF outputs."""

from __future__ import annotations

from extractor_app.record_exporter.exporters.base import BaseExporter
from extractor_app.record_exporter.exporters.csv_exporter import CsvExporter
from extractor_app.record_exporter.exporters.excel_exporter import ExcelExporter
from extractor_app.record_exporter.exporters.json_exporter import JsonExporter
from extractor_app.record_exporter.exporters.pdf_exporter import PdfExporter
from extractor_app.schemas import ExportFormat

EXPORTERS: dict[ExportFormat, BaseExporter] = {
    "xlsx": ExcelExporter(),
    "csv": CsvExporter(),
    "json": JsonExporter(),
    "pdf": PdfExporter(),
}


def get_exporter(fmt: str) -> BaseExporter:
    normalized = (fmt or "").strip().lower()
    exporter = EXPORTERS.get(normalized)  # type: ignore[arg-type]
    if exporter is None:
        raise ValueError(f"Unsupported export format: {fmt}")
    return exporter
