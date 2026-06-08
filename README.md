# Forecast v1

`Forecast v1` is the current saved version of the Zoom Cost Explorer app.

It is a FastAPI + Postgres web application for exploring Zoom/OCI usage by month, by application, and by raw consumption row, with editable environment split mappings.

## Current functionality

- Shows monthly summary cards with:
  `month`, per-application spend, and total monthly spend
- Lets you click a month to open a month breakdown page
- Lets you click an application inside a month to open its raw usage rows
- Calculates environment-level dollar and unit values from:
  `percent_dev`, `percent_test`, `percent_staging`, `percent_prod`
- Supports editing the `Dev/Test/Staging/Prod Split` directly from the Application Raw Data page
- Saves split changes back to Postgres and refreshes derived values after save

## Pages

### `/`

Monthly summary page.

Each month card shows:
- month label
- application totals
- total month spend

Each month is clickable.

### `/months/{month_key}`

Month drill-down page.

For each application in that month, the page shows rows with:
- region
- SKU
- subscription ID
- service
- dev/test/staging/prod percentages
- dev/test/staging/prod dollar values
- dev/test/staging/prod unit values

Each application name is clickable.

### `/applications/{application_name}`

Application Raw Data page.

This page shows raw rows associated with the selected application, including:
- usage record ID
- date
- plan number
- subscription ID
- SKU / Product
- data center
- service
- `Dev/Test/Staging/Prod Split`
- usage quantity
- computed amount
- dev/test/staging/prod dollar values

## Database schema

### `raw_data_schema`

Purpose:
stores the raw consumption rows

Columns:
- `usage_record_id` — primary key
- `subscription_plan_number`
- `subscription_id`
- `sku_product`
- `uom`
- `usage_quantity`
- `compute_type`
- `metered_service_date`
- `currency`
- `computed_amount`
- `computed_amount_cd`
- `overage`
- `data_center`
- `unit_rate_card`
- `service_summary`
- `pillar`
- `composition_summary`

### `application_name_schema`

Purpose:
stores the reusable application mapping and environment split for a specific:
`sku + subscription_id + subscription_plan_number + datacenter`

Columns:
- `sku`
- `subscription_id`
- `subscription_plan_number`
- `datacenter`
- `application_name`
- `percent_dev`
- `percent_test`
- `percent_staging`
- `percent_prod`

Primary key:
- `(sku, subscription_id, subscription_plan_number, datacenter)`

### Relationship

`raw_data_schema (sku_product, subscription_id, subscription_plan_number, data_center)`
references
`application_name_schema (sku, subscription_id, subscription_plan_number, datacenter)`

This means:
- one row in `application_name_schema` can apply to many raw rows
- editing a split updates the shared mapping row, not just one single raw row

## Editable fields and behavior

### Editable field

The editable field in `Forecast v1` is:
- `Dev/Test/Staging/Prod Split`

This field is shown on the Application Raw Data page as a compact string like:

```text
50/50/0/0
```

That means:
- dev = 50
- test = 50
- staging = 0
- prod = 0

### Save behavior

When you edit the split and click `Save`:

1. The app parses the string into:
   `percent_dev`, `percent_test`, `percent_staging`, `percent_prod`
2. The app updates the matching row in `application_name_schema`
3. The page reloads
4. `Dev $`, `Test $`, `Staging $`, and `Prod $` are recalculated from the new percentages

### Validation rules

The split must:
- contain exactly 4 values
- use `/` as the separator
- contain only numeric values
- have no negative numbers
- sum to exactly `100`

Valid examples:

```text
100/0/0/0
50/50/0/0
25/25/25/25
```

Invalid examples:

```text
50/50/10
50/50/10/10/10
100/50/0/0
-10/110/0/0
abc/50/25/25
```

## Startup without Docker

Run these commands from:

```bash
cd /Users/rio/Desktop/Projects/project1
```

### 1. Create and activate the virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Initialize local Postgres the first time only

```bash
mkdir -p .pgdata .pglog
initdb -D .pgdata
```

### 3. Start Postgres

```bash
pg_ctl -D .pgdata -l .pglog/postgres.log -o "-p 5432" start
```

### 4. Create the database the first time only

```bash
createdb -p 5432 zoom_cost_app
```

### 5. Point the app to the local database

```bash
export DATABASE_URL=postgresql+psycopg://$USER@localhost:5432/zoom_cost_app
```

### 6. Seed the workbook data

```bash
python scripts/seed_demo_data.py --reset
```

By default this loads:

`/Users/rio/Desktop/Zoom/outputs/zoom_spa_april_columns/Zoom_SPA_April_DummyData_30Rows.xlsx`

To load a different workbook:

```bash
python scripts/seed_demo_data.py --reset --xlsx /absolute/path/to/file.xlsx
```

### 7. Start the web app

```bash
uvicorn app.main:app --reload
```

### 8. Open the app

```text
http://127.0.0.1:8000
```

## Reload during development

Run the app with:

```bash
uvicorn app.main:app --reload
```

Then:
- Python file changes will trigger an automatic reload
- HTML template changes usually only need a browser refresh
- CSS changes usually only need a browser refresh

If the server was started without `--reload`, stop it with `Ctrl+C` and start it again.

## Stop vs destroy

### Stop the app

Stop the web server:

```bash
Ctrl+C
```

Stop Postgres:

```bash
pg_ctl -D .pgdata stop
```

This keeps your local database files and data.

### Destroy the local environment

If you want to completely remove the local database files for this app:

1. Stop the app and Postgres
2. Drop the database if Postgres is running:

```bash
dropdb -p 5432 zoom_cost_app
```

3. Remove the local Postgres files:

```bash
rm -rf .pgdata .pglog
```

4. Optionally remove the Python virtual environment:

```bash
rm -rf .venv
```

This deletes the local database cluster and local Python environment for this app.

## Docker note

The repo includes `docker-compose.yml`, but `Forecast v1` is fully documented and runnable without Docker.

## Frontend (Hello World)

A minimal static frontend has been added at `frontend/` for quick local testing.

- Files: [frontend/index.html](frontend/index.html), [frontend/style.css](frontend/style.css), [frontend/app.js](frontend/app.js), [frontend/start_frontend.sh](frontend/start_frontend.sh)

Run it locally (from the project root):

```bash
chmod +x frontend/start_frontend.sh
./frontend/start_frontend.sh
```

Then open: http://127.0.0.1:8000

