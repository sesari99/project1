from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, ForeignKeyConstraint, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class ApplicationNameSchema(Base):
    __tablename__ = "application_name_schema"

    sku: Mapped[str] = mapped_column(String(500), primary_key=True)
    subscription_id: Mapped[str] = mapped_column(String(50), primary_key=True)
    subscription_plan_number: Mapped[str] = mapped_column(String(50), primary_key=True)
    datacenter: Mapped[str] = mapped_column(String(100), primary_key=True)
    application_name: Mapped[str] = mapped_column(String(255), index=True)
    percent_dev: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"))
    percent_test: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"))
    percent_staging: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00")
    )
    percent_prod: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), default=Decimal("0.00")
    )

    raw_records: Mapped[list["RawDataSchema"]] = relationship(
        back_populates="application_mapping"
    )


class RawDataSchema(Base):
    __tablename__ = "raw_data_schema"
    __table_args__ = (
        ForeignKeyConstraint(
            [
                "sku_product",
                "subscription_id",
                "subscription_plan_number",
                "data_center",
            ],
            [
                "application_name_schema.sku",
                "application_name_schema.subscription_id",
                "application_name_schema.subscription_plan_number",
                "application_name_schema.datacenter",
            ],
        ),
    )

    usage_record_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subscription_plan_number: Mapped[str] = mapped_column(String(50), nullable=False)
    subscription_id: Mapped[str] = mapped_column(String(50), nullable=False)
    sku_product: Mapped[str] = mapped_column(String(500), nullable=False)
    uom: Mapped[Optional[str]] = mapped_column(String(100))
    usage_quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6))
    compute_type: Mapped[Optional[str]] = mapped_column(String(100))
    metered_service_date: Mapped[Optional[date]] = mapped_column(Date, index=True)
    currency: Mapped[Optional[str]] = mapped_column(String(10))
    computed_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    computed_amount_cd: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2))
    overage: Mapped[Optional[bool]] = mapped_column(Boolean)
    data_center: Mapped[str] = mapped_column(String(100), nullable=False)
    unit_rate_card: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6))
    service_summary: Mapped[Optional[str]] = mapped_column(String(100))
    pillar: Mapped[Optional[str]] = mapped_column(String(100))
    composition_summary: Mapped[Optional[str]] = mapped_column(String(100))

    application_mapping: Mapped[Optional[ApplicationNameSchema]] = relationship(
        back_populates="raw_records"
    )
