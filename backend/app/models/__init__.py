"""SQLAlchemy ORM models.

Import every model module here so Alembic's autogenerate sees all tables via
``Base.metadata``.
"""

from app.database.base import Base
from app.models.maintenance_report import MaintenanceReport
from app.models.prediction import Prediction
from app.models.telemetry import TelemetryReading

__all__ = ["Base", "Prediction", "TelemetryReading", "MaintenanceReport"]
