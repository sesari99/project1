from __future__ import annotations

from pathlib import Path
from typing import Optional
from urllib.parse import urlencode

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from .config import get_settings
from .database import Base, engine, get_db
from .services import (
    fetch_application_detail,
    fetch_month_cards,
    fetch_month_detail,
    update_environment_split,
)


settings = get_settings()
app = FastAPI(title=settings.app_title)

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/", response_class=HTMLResponse)
def index(request: Request, db: Session = Depends(get_db)):
    months = fetch_month_cards(db)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "title": settings.app_title,
            "months": months,
        },
    )


@app.get("/months/{month_key}", response_class=HTMLResponse)
def month_detail(request: Request, month_key: str, db: Session = Depends(get_db)):
    detail = fetch_month_detail(db, month_key)
    if not detail["applications"]:
        raise HTTPException(status_code=404, detail="Month not found")

    return templates.TemplateResponse(
        request,
        "month_detail.html",
        {
            "title": f"{detail['month_label']} Breakdown",
            "detail": detail,
        },
    )


@app.get("/applications/{application_name}", response_class=HTMLResponse)
def application_detail(
    request: Request,
    application_name: str,
    month: Optional[str] = None,
    updated: Optional[str] = None,
    error: Optional[str] = None,
    db: Session = Depends(get_db),
):
    detail = fetch_application_detail(db, application_name, month)
    if not detail["records"]:
        raise HTTPException(status_code=404, detail="Application not found")

    return templates.TemplateResponse(
        request,
        "application_detail.html",
        {
            "title": f"{application_name} Raw Data",
            "detail": detail,
            "updated": updated,
            "error": error,
        },
    )


@app.post("/applications/{application_name}/environment-split")
def save_environment_split(
    application_name: str,
    sku: str = Form(...),
    subscription_id: str = Form(...),
    subscription_plan_number: str = Form(...),
    datacenter: str = Form(...),
    environment_split: str = Form(...),
    month: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    query_params: dict[str, str] = {}
    if month:
        query_params["month"] = month

    try:
        saved_split = update_environment_split(
            db,
            sku=sku,
            subscription_id=subscription_id,
            subscription_plan_number=subscription_plan_number,
            datacenter=datacenter,
            environment_split=environment_split,
        )
        query_params["updated"] = saved_split
    except ValueError as exc:
        query_params["error"] = str(exc)

    location = f"/applications/{application_name}"
    if query_params:
        location += "?" + urlencode(query_params)
    return RedirectResponse(url=location, status_code=303)
