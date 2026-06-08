from __future__ import annotations

import argparse
from datetime import datetime
from decimal import Decimal
from pathlib import Path
import sys

from openpyxl import load_workbook
from sqlalchemy import delete

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.database import Base, SessionLocal, engine
from app.models import ApplicationNameSchema, RawDataSchema


DEFAULT_XLSX = Path(
    "/Users/rio/Desktop/Zoom/outputs/zoom_spa_april_columns/Zoom_SPA_April_DummyData_30Rows.xlsx"
)


def as_text(value) -> str:
    if value is None:
        return ""
    return str(value).strip()


def as_decimal(value) -> Decimal:
    if value in (None, ""):
        return Decimal("0.00")
    return Decimal(str(value))


def as_bool(value) -> bool:
    text = as_text(value).lower()
    return text in {"true", "1", "yes"}


def as_date(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if hasattr(value, "year") and hasattr(value, "month") and hasattr(value, "day"):
        return value
    return datetime.strptime(str(value), "%Y-%m-%d").date()


def load_rows(xlsx_path: Path) -> tuple[list[str], list[list]]:
    workbook = load_workbook(xlsx_path, data_only=True)
    sheet = workbook.active
    rows = list(sheet.iter_rows(values_only=True))
    return list(rows[0]), [list(row) for row in rows[1:] if any(cell is not None for cell in row)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--xlsx", type=Path, default=DEFAULT_XLSX)
    parser.add_argument("--reset", action="store_true")
    args = parser.parse_args()

    headers, rows = load_rows(args.xlsx)
    index = {header: position for position, header in enumerate(headers)}

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as session:
        if args.reset:
            session.execute(delete(RawDataSchema))
            session.execute(delete(ApplicationNameSchema))
            session.commit()

        existing_mappings = set(
            session.query(
                ApplicationNameSchema.sku,
                ApplicationNameSchema.subscription_id,
                ApplicationNameSchema.subscription_plan_number,
                ApplicationNameSchema.datacenter,
            ).all()
        )

        for row in rows:
            mapping_key = (
                as_text(row[index["SKU/Product"]]),
                as_text(row[index["Subscription Id"]]),
                as_text(row[index["Subscription Plan Number"]]),
                as_text(row[index["Data Center"]]),
            )

            if mapping_key not in existing_mappings:
                mapping = ApplicationNameSchema(
                    sku=mapping_key[0],
                    subscription_id=mapping_key[1],
                    subscription_plan_number=mapping_key[2],
                    datacenter=mapping_key[3],
                    application_name=as_text(row[index["application name"]]),
                    percent_dev=as_decimal(row[index["percent dev"]]),
                    percent_test=as_decimal(row[index["percent test"]]),
                    percent_staging=as_decimal(row[index["percent staging"]]),
                    percent_prod=as_decimal(row[index["percent prod"]]),
                )
                session.add(mapping)
                existing_mappings.add(mapping_key)

        session.flush()

        for row in rows:
            raw = RawDataSchema(
                subscription_plan_number=as_text(row[index["Subscription Plan Number"]]),
                subscription_id=as_text(row[index["Subscription Id"]]),
                sku_product=as_text(row[index["SKU/Product"]]),
                uom=as_text(row[index["UOM"]]),
                usage_quantity=as_decimal(row[index["Usage Quantity"]]),
                compute_type=as_text(row[index["Compute Type"]]),
                metered_service_date=as_date(row[index["Metered Service Date"]]),
                currency=as_text(row[index["Currency"]]),
                computed_amount=as_decimal(row[index["Computed Amount"]]),
                computed_amount_cd=as_decimal(row[index["Computed Amount CD"]]),
                overage=as_bool(row[index["Overage"]]),
                data_center=as_text(row[index["Data Center"]]),
                unit_rate_card=as_decimal(row[index["Unit Rate Card"]]),
                service_summary=as_text(row[index["Service Summary"]]),
                pillar=as_text(row[index["Pillar"]]),
                composition_summary=as_text(row[index["Composition Summary"]]),
            )
            session.add(raw)

        session.commit()

    print(f"Loaded {len(rows)} rows from {args.xlsx}")


if __name__ == "__main__":
    main()
