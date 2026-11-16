# KumbhFlow AI v2.0 - Backend

Spatial graph modeling, PostGIS database schemas, Redis live telemetry cache, NetworkX topology routing, predictive stampede forecasting, and FastAPI async services.

## Directory Structure
- `app/core/`: Configuration (`config.py`) and Database engine (`database.py`)
- `app/models/`: SQLAlchemy 2.0 and GeoAlchemy2 ORM models (`spatial.py`)
- `app/schemas/`: Pydantic v2 schemas:
  - `spatial.py`: Leaflet RFC 7946 GeoJSON serializers
  - `telemetry.py`: Live state, simulator & batch ingestion schemas
  - `prediction.py`: Multi-horizon forecasts & stampede alert schemas
  - `routing.py`: Evacuation routing & tactical prescription schemas
- `app/services/`:
  - `graph_service.py`: NetworkX in-memory dynamic graph routing service
  - `telemetry_service.py`: Redis hot state, SSE broadcaster & DB bulk flush worker
  - `crowd_simulator.py`: Weidmann walking speed physics & surge scenarios
  - `prediction_engine.py`: Time-series momentum & logistic stampede probability
  - `routing_engine.py`: Multi-objective evacuation solver & tactical orders
- `app/static/`:
  - `index.html`: Phase 4 Real-Time Operations Command Center Dashboard
  - `css/styles.css`: Tactical Dark UI layout and CSS pulse animations
  - `js/app.js`: Leaflet GIS map controller, SSE stream client, and interactive routing engine
- `app/seed/`: Realistic Prayagraj Sangam spatial dataset seed script (`kumbh_graph_seed.py`, `seed_data.py`)
- `app/api/v1/`:
  - `spatial.py`: REST endpoints for Leaflet.js GeoJSON visualization and graph overview
  - `telemetry.py`: Ingestion, live state snapshots, SSE stream, and simulator controls
  - `prediction.py`: Multi-horizon forecasts & proactive safety alerts
  - `routing.py`: Dynamic evacuation routes, detours, and tactical prescriptions
- `migrations/`: Idempotent raw PostGIS SQL schema migrations (`001_init_spatial_schema.sql`)
- `tests/`:
  - `test_phase1.py`: Spatial graph integrity & GeoJSON serialization tests
  - `test_phase2.py`: Telemetry, Redis state & physics simulator tests
  - `test_phase3.py`: Prediction momentum, evacuation routing & tactical prescriptions tests
  - `test_phase4.py`: Command Center Dashboard, static assets & full E2E pipeline tests
