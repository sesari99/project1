from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from sqlalchemy import and_, extract, func, select
from sqlalchemy.orm import Session

from .models import ApplicationNameSchema, RawDataSchema


ZERO = Decimal("0.00")
HUNDRED = Decimal("100.00")


def money(value: Optional[Decimal]) -> Decimal:
    return (value or ZERO).quantize(Decimal("0.01"))


def quantity(value: Optional[Decimal]) -> Decimal:
    return (value or ZERO).quantize(Decimal("0.000001"))


def env_value(amount: Optional[Decimal], percent: Optional[Decimal]) -> Decimal:
    computed = (amount or ZERO) * (percent or ZERO) / HUNDRED
    return computed.quantize(Decimal("0.01"))


def env_unit(units: Optional[Decimal], percent: Optional[Decimal]) -> Decimal:
    computed = (units or ZERO) * (percent or ZERO) / HUNDRED
    return computed.quantize(Decimal("0.000001"))


def compact_percent(value: Optional[Decimal]) -> str:
    decimal_value = Decimal(value or ZERO)
    text = format(decimal_value.quantize(Decimal("0.01")), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


@dataclass
class MonthCard:
    month_key: str
    month_label: str
    app_totals: list[dict]
    total_month_amount: Decimal


def fetch_month_cards(db: Session) -> list[MonthCard]:
    month_expr = func.to_char(RawDataSchema.metered_service_date, "YYYY-MM")
    label_expr = func.to_char(RawDataSchema.metered_service_date, "Mon YYYY")
    stmt = (
        select(
            month_expr.label("month_key"),
            label_expr.label("month_label"),
            ApplicationNameSchema.application_name,
            func.sum(RawDataSchema.computed_amount).label("total_amount"),
        )
        .join(
            ApplicationNameSchema,
            (
                (RawDataSchema.sku_product == ApplicationNameSchema.sku)
                & (RawDataSchema.subscription_id == ApplicationNameSchema.subscription_id)
                & (
                    RawDataSchema.subscription_plan_number
                    == ApplicationNameSchema.subscription_plan_number
                )
                & (RawDataSchema.data_center == ApplicationNameSchema.datacenter)
            ),
        )
        .group_by(month_expr, label_expr, ApplicationNameSchema.application_name)
        .order_by(month_expr.desc(), ApplicationNameSchema.application_name.asc())
    )

    rows = db.execute(stmt).all()
    cards_by_month: OrderedDict[str, MonthCard] = OrderedDict()

    for row in rows:
        if row.month_key not in cards_by_month:
            cards_by_month[row.month_key] = MonthCard(
                month_key=row.month_key,
                month_label=row.month_label,
                app_totals=[],
                total_month_amount=ZERO,
            )
        card = cards_by_month[row.month_key]
        total_amount = money(row.total_amount)
        card.app_totals.append(
            {
                "application_name": row.application_name,
                "amount": total_amount,
            }
        )
        card.total_month_amount += total_amount

    return list(cards_by_month.values())


def parse_month_key(month_key: str) -> tuple[int, int]:
    year_text, month_text = month_key.split("-", maxsplit=1)
    return int(year_text), int(month_text)


def parse_environment_split(split_text: str) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    pieces = [piece.strip() for piece in split_text.split("/")]
    if len(pieces) != 4:
        raise ValueError("Environment split must have four values like 50/50/0/0.")

    try:
        values = tuple(Decimal(piece) for piece in pieces)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("Environment split must contain only numeric values.") from exc

    if any(value < ZERO for value in values):
        raise ValueError("Environment split values cannot be negative.")

    if sum(values) != HUNDRED:
        raise ValueError("Environment split values must sum to 100.")

    return values


def fetch_month_detail(db: Session, month_key: str) -> dict:
    year_value, month_value = parse_month_key(month_key)

    rows_stmt = (
        select(RawDataSchema, ApplicationNameSchema)
        .join(
            ApplicationNameSchema,
            (
                (RawDataSchema.sku_product == ApplicationNameSchema.sku)
                & (RawDataSchema.subscription_id == ApplicationNameSchema.subscription_id)
                & (
                    RawDataSchema.subscription_plan_number
                    == ApplicationNameSchema.subscription_plan_number
                )
                & (RawDataSchema.data_center == ApplicationNameSchema.datacenter)
            ),
        )
        .where(extract("year", RawDataSchema.metered_service_date) == year_value)
        .where(extract("month", RawDataSchema.metered_service_date) == month_value)
        .order_by(
            ApplicationNameSchema.application_name.asc(),
            RawDataSchema.service_summary.asc(),
            RawDataSchema.data_center.asc(),
            RawDataSchema.usage_record_id.asc(),
        )
    )
    results = db.execute(rows_stmt).all()
    if not results:
        return {"month_key": month_key, "month_label": month_key, "applications": []}

    applications: OrderedDict[str, dict] = OrderedDict()
    month_total = ZERO
    month_label = results[0][0].metered_service_date.strftime("%B %Y")

    for raw, mapping in results:
        app_bucket = applications.setdefault(
            mapping.application_name,
            {
                "application_name": mapping.application_name,
                "total_amount": ZERO,
                "records": [],
            },
        )

        amount = money(raw.computed_amount)
        units = quantity(raw.usage_quantity)
        dev_percent = Decimal(mapping.percent_dev or ZERO)
        test_percent = Decimal(mapping.percent_test or ZERO)
        staging_percent = Decimal(mapping.percent_staging or ZERO)
        prod_percent = Decimal(mapping.percent_prod or ZERO)

        record = {
            "usage_record_id": raw.usage_record_id,
            "region": raw.data_center,
            "sku": raw.sku_product,
            "subscription_id": raw.subscription_id,
            "subscription_plan_number": raw.subscription_plan_number,
            "service": raw.service_summary,
            "composition_summary": raw.composition_summary,
            "computed_amount": amount,
            "usage_quantity": units,
            "percent_dev": dev_percent,
            "percent_test": test_percent,
            "percent_staging": staging_percent,
            "percent_prod": prod_percent,
            "dev_dollar_value": env_value(amount, dev_percent),
            "dev_unit_value": env_unit(units, dev_percent),
            "test_dollar_value": env_value(amount, test_percent),
            "test_unit_value": env_unit(units, test_percent),
            "staging_dollar_value": env_value(amount, staging_percent),
            "staging_unit_value": env_unit(units, staging_percent),
            "prod_dollar_value": env_value(amount, prod_percent),
            "prod_unit_value": env_unit(units, prod_percent),
        }

        app_bucket["records"].append(record)
        app_bucket["total_amount"] += amount
        month_total += amount

    return {
        "month_key": month_key,
        "month_label": month_label,
        "applications": list(applications.values()),
        "month_total": month_total,
    }


def fetch_application_detail(
    db: Session, application_name: str, month_key: Optional[str] = None
) -> dict:
    stmt = (
        select(RawDataSchema, ApplicationNameSchema)
        .join(
            ApplicationNameSchema,
            (
                (RawDataSchema.sku_product == ApplicationNameSchema.sku)
                & (RawDataSchema.subscription_id == ApplicationNameSchema.subscription_id)
                & (
                    RawDataSchema.subscription_plan_number
                    == ApplicationNameSchema.subscription_plan_number
                )
                & (RawDataSchema.data_center == ApplicationNameSchema.datacenter)
            ),
        )
        .where(ApplicationNameSchema.application_name == application_name)
        .order_by(
            RawDataSchema.metered_service_date.desc(),
            RawDataSchema.usage_record_id.asc(),
        )
    )

    if month_key:
        year_value, month_value = parse_month_key(month_key)
        stmt = stmt.where(extract("year", RawDataSchema.metered_service_date) == year_value)
        stmt = stmt.where(extract("month", RawDataSchema.metered_service_date) == month_value)

    results = db.execute(stmt).all()
    records = []
    total_amount = ZERO

    for raw, mapping in results:
        amount = money(raw.computed_amount)
        units = quantity(raw.usage_quantity)
        dev_percent = Decimal(mapping.percent_dev or ZERO)
        test_percent = Decimal(mapping.percent_test or ZERO)
        staging_percent = Decimal(mapping.percent_staging or ZERO)
        prod_percent = Decimal(mapping.percent_prod or ZERO)
        records.append(
            {
                "usage_record_id": raw.usage_record_id,
                "subscription_plan_number": raw.subscription_plan_number,
                "subscription_id": raw.subscription_id,
                "sku_product": raw.sku_product,
                "mapping_sku": mapping.sku,
                "mapping_subscription_id": mapping.subscription_id,
                "mapping_subscription_plan_number": mapping.subscription_plan_number,
                "mapping_datacenter": mapping.datacenter,
                "uom": raw.uom,
                "usage_quantity": units,
                "compute_type": raw.compute_type,
                "metered_service_date": raw.metered_service_date,
                "currency": raw.currency,
                "computed_amount": amount,
                "computed_amount_cd": money(raw.computed_amount_cd),
                "overage": raw.overage,
                "data_center": raw.data_center,
                "unit_rate_card": raw.unit_rate_card,
                "service_summary": raw.service_summary,
                "pillar": raw.pillar,
                "composition_summary": raw.composition_summary,
                "percent_dev": dev_percent,
                "percent_test": test_percent,
                "percent_staging": staging_percent,
                "percent_prod": prod_percent,
                "environment_split": "/".join(
                    [
                        compact_percent(dev_percent),
                        compact_percent(test_percent),
                        compact_percent(staging_percent),
                        compact_percent(prod_percent),
                    ]
                ),
                "dev_dollar_value": env_value(amount, dev_percent),
                "dev_unit_value": env_unit(units, dev_percent),
                "test_dollar_value": env_value(amount, test_percent),
                "test_unit_value": env_unit(units, test_percent),
                "staging_dollar_value": env_value(amount, staging_percent),
                "staging_unit_value": env_unit(units, staging_percent),
                "prod_dollar_value": env_value(amount, prod_percent),
                "prod_unit_value": env_unit(units, prod_percent),
            }
        )
        total_amount += amount

    return {
        "application_name": application_name,
        "records": records,
        "total_amount": total_amount,
        "month_key": month_key,
    }


def update_environment_split(
    db: Session,
    *,
    sku: str,
    subscription_id: str,
    subscription_plan_number: str,
    datacenter: str,
    environment_split: str,
) -> str:
    percent_dev, percent_test, percent_staging, percent_prod = parse_environment_split(
        environment_split
    )

    mapping = db.scalar(
        select(ApplicationNameSchema).where(
            and_(
                ApplicationNameSchema.sku == sku,
                ApplicationNameSchema.subscription_id == subscription_id,
                ApplicationNameSchema.subscription_plan_number == subscription_plan_number,
                ApplicationNameSchema.datacenter == datacenter,
            )
        )
    )

    if mapping is None:
        raise ValueError("Application mapping row not found.")

    mapping.percent_dev = percent_dev
    mapping.percent_test = percent_test
    mapping.percent_staging = percent_staging
    mapping.percent_prod = percent_prod
    db.commit()

    return "/".join(
        [
            compact_percent(percent_dev),
            compact_percent(percent_test),
            compact_percent(percent_staging),
            compact_percent(percent_prod),
        ]
    )
