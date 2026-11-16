# KumbhFlow AI v2.0
> **Real-Time Crowd Safety, Stampede Prevention & Dynamic Spatial Graph Routing Platform**
> Modeled on the Prayagraj Kumbh Mela / Triveni Sangam Confluence area (`25.4280° N, 81.8850° E`).

---

## 🏛️ System Overview

KumbhFlow AI v2.0 models massive religious gatherings as dynamic directed spatial networks $G = (V, E)$, where:
- **Vertices ($V$ / `zones`):** Distinct geofenced sectors (Bathing Ghats, Holding Buffers, Transit Hubs, Intersections, Field Hospitals). Each zone enforces strict safety capacity ($2.0\text{ persons/m}^2$) and critical stampede thresholds ($4.0\text{ persons/m}^2$).
- **Directed Edges ($E$ / `corridors`):** Arterial roads, pontoon bridges, one-way channels, and emergency response routes equipped with physical width, max throughput, and dynamic congestion penalties.
- **Dynamic Routing:** Real-time crowd redistribution avoiding bottlenecks and pontoon bridge gridlocks.

---

## 📂 Phase 1 Architecture & Directory Tree

```text
d:/Kumbhflow/
└── backend/
    ├── app/
    │   ├── api/
    │   │   ├── __init__.py
    │   │   └── v1/
    │   │       ├── __init__.py
    │   │       ├── spatial.py               # GeoJSON FeatureCollection endpoints & routing
    │   │       ├── telemetry.py             # Sub-15ms live state, SSE streams & simulator controls
    │   │       ├── prediction.py            # Multi-horizon forecasts & stampede early-warning alerts
    │   │       └── routing.py               # Dynamic evacuation paths, detours & tactical prescriptions
    │   ├── core/
    │   │   ├── __init__.py
    │   │   ├── config.py                   # Pydantic v2 BaseSettings (DATABASE_URL, REDIS_URL)
    │   │   └── database.py                 # Async SQLAlchemy 2.0 engine + PostGIS health check
    │   ├── models/
    │   │   ├── __init__.py
    │   │   └── spatial.py                  # SQLAlchemy + GeoAlchemy2 ORM models
    │   ├── schemas/
    │   │   ├── __init__.py
    │   │   ├── spatial.py                  # Pydantic v2 schemas & Leaflet RFC 7946 serializers
    │   │   ├── telemetry.py                # Live state, simulator & batch ingestion schemas
    │   │   ├── prediction.py               # Multi-horizon forecasts & stampede alert schemas
    │   │   └── routing.py                  # Evacuation routing & tactical prescription schemas
    │   ├── seed/
    │   │   ├── __init__.py
    │   │   ├── seed_data.py                # 12 Sangam Nodes & 15 Directed Corridors
    │   │   └── kumbh_graph_seed.py         # PostGIS database seeder & graph verification
    │   ├── services/
    │   │   ├── __init__.py
    │   │   ├── graph_service.py            # NetworkX in-memory topology & dynamic weights
    │   │   ├── telemetry_service.py        # Redis hot state, SSE broadcaster & DB flush worker
    │   │   ├── crowd_simulator.py          # Weidmann walking speed physics & surge scenarios
    │   │   ├── prediction_engine.py        # Time-series momentum & logistic stampede probability
    │   │   └── routing_engine.py           # Multi-objective evacuation solver & tactical orders
    │   ├── static/                         # Phase 4 Command Center UI Web Assets
    │   │   ├── css/
    │   │   │   └── styles.css              # Tactical Dark UI theme & pulse animations
    │   │   ├── js/
    │   │   │   └── app.js                  # Leaflet map, SSE stream consumer & routing visuals
    │   │   └── index.html                  # Single-Page Command Center application
    │   ├── __init__.py
    │   └── main.py                         # FastAPI async lifespan app & health router
    ├── migrations/
    │   └── 001_init_spatial_schema.sql     # Idempotent PostGIS SQL DDL & GIST indexes
    ├── tests/
    │   ├── test_phase1.py                  # Spatial topology & PostGIS ORM tests
    │   ├── test_phase2.py                  # Telemetry, Redis state & physics simulator tests
    │   ├── test_phase3.py                  # Prediction momentum, evacuation routing & prescriptions tests
    │   └── test_phase4.py                  # Command Center UI, static assets & full E2E pipeline tests
    ├── .env.example                        # Configuration template
    ├── .env                                # Local environment settings
    ├── requirements.txt                    # Pinned production dependencies
    └── README.md
├── frontend/                               # Standalone Command Center Web App
│   ├── css/
│   │   └── styles.css
│   ├── js/
│   │   └── app.js
│   └── index.html
└── run.py
```

---

## 🚀 Quickstart Guide

### 1. Prerequisites
- Python 3.11+
- PostgreSQL 16+ with **PostGIS** extension enabled (e.g. Neon Serverless Postgres, Supabase, or Local Docker PostGIS)
- Upstash Redis or Local Redis

### 2. Setup Virtual Environment & Install Dependencies
```bash
cd backend
python -m venv venv
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
```

### 3. Configure Database Credentials
Edit `backend/.env` with your PostGIS database connection:
```env
DATABASE_URL=postgresql+asyncpg://<username>:<password>@<host>:<port>/<dbname>?ssl=require
REDIS_URL=redis://localhost:6379/0
```
*(Note: Neon or Supabase connection strings starting with `postgres://` or `postgresql://` are automatically normalized to asyncpg format)*

### 4. Execute PostGIS Migration
Run the idempotent SQL migration against your database:
```bash
# If running from workspace root (D:\Kumbhflow):
psql "$DATABASE_URL" -f backend/migrations/001_init_spatial_schema.sql

# If running from inside backend/ (D:\Kumbhflow\backend):
psql "$DATABASE_URL" -f migrations/001_init_spatial_schema.sql
```

### 5. Seed Realistic Prayagraj Sangam Spatial Graph
```bash
python -m app.seed.kumbh_graph_seed
```
This initializes:
- 12 geospatial sectors around Sangam with calculated safe/critical capacities.
- 15 directed pathways including Pontoon Bridges 1 & 2, Grand Trunk approach, and emergency spurs.
- Baseline telemetry snapshots.
- Verifies NetworkX graph connectivity and path routing.

### 6. Launch the FastAPI Backend
```bash
# Option A: From workspace root (D:\Kumbhflow):
py -3.11 run.py

# Option B: Using uvicorn from workspace root:
uvicorn --app-dir backend app.main:app --host 0.0.0.0 --port 8000 --reload

# Option C: From inside backend/ (D:\Kumbhflow\backend):
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive Swagger Documentation will be available at:
👉 **`http://localhost:8000/docs`**

### 7. Run Automated Tests
```bash
# From workspace root (D:\Kumbhflow):
py -3.11 -m pytest -v

# Or from backend/ directory:
cd backend
py -3.11 -m pytest tests/test_phase1.py -v
```

---

## 🗺️ Key Spatial API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | PostGIS extension verification, DB latency & graph state |
| `GET` | `/api/v1/spatial/zones` | Leaflet-ready GeoJSON `FeatureCollection` for all 12 zones |
| `GET` | `/api/v1/spatial/corridors` | Leaflet-ready GeoJSON `FeatureCollection` for all corridors |
| `GET` | `/api/v1/spatial/overview` | Consolidated spatial graph + NetworkX topology metrics |
| `GET` | `/api/v1/spatial/route` | Dynamic safest path minimizing crowd congestion |
| `POST`| `/api/v1/spatial/seed` | Trigger async database seeding via HTTP |

---

## ⚡ Crowd Telemetry & Simulator Endpoints (Phase 2)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/telemetry/ingest` | Ingest external / CCTV batch telemetry payloads |
| `GET` | `/api/v1/telemetry/live` | Sub-15ms live state snapshot of all zones and corridors |
| `GET` | `/api/v1/telemetry/stream` | **Server-Sent Events (SSE)** real-time stream (`text/event-stream`) |
| `POST` | `/api/v1/telemetry/simulator/control` | Control scenario modes, pause/resume, or inject crowd surges |
| `GET` | `/api/v1/telemetry/simulator/status` | Current physics simulator state and active bottlenecks |
| `GET` | `/api/v1/telemetry/history/{zone_id}` | 30-tick sliding-window time-series history for a zone |

---

## 🎮 PowerShell Terminal Testing Commands

### 1. Watch Live SSE Telemetry Stream in Terminal
```powershell
curl.exe -N http://localhost:8000/api/v1/telemetry/stream
```

### 2. Trigger `SHAHI_SNAN_SURGE` (3.5x Royal Bathing Peak)
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/telemetry/simulator/control" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"action": "set_scenario", "scenario": "SHAHI_SNAN_SURGE"}'
```

### 3. Inject Pontoon Bridge Blockage (Drop Pontoon Bridge 2 Throughput by 90%)
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/telemetry/simulator/control" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"action": "set_scenario", "scenario": "PONTOON_BRIDGE_BLOCKAGE"}'
```

### 4. Inject Instant Crowd Surge (+5,000 Pilgrims at Sangam Nose)
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/telemetry/simulator/control" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"action": "inject_surge", "surge_zone_id": "GHAT_SANGAM_NOSE", "surge_count": 5000}'
```

### 5. Fetch Sub-15ms Live Telemetry Snapshot
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/telemetry/live" | ConvertTo-Json -Depth 4
```

---

## 🔮 Predictive Early Warning & Dynamic Routing Endpoints (Phase 3)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/v1/prediction/forecast` | System-wide multi-horizon (`T+5`, `T+15`, `T+30`) density forecasts & stampede probability |
| `GET` | `/api/v1/prediction/forecast/{zone_id}` | Sector risk forecast, time-to-stampede, and density momentum ($d\rho/dt$) |
| `GET` | `/api/v1/prediction/alerts` | Active early-warning safety alerts broadcasted before physical crush |
| `POST`| `/api/v1/routing/evacuate` | Dynamic multi-objective evacuation path solver with detours & flow split |
| `GET` | `/api/v1/routing/evacuate` | Evacuation route calculation via URL query parameters |
| `GET` | `/api/v1/routing/prescriptions` | Tactical field orders for police, gate commanders, and PA systems |

---

## 🕹️ Phase 3 PowerShell Testing Commands

### 6. Query System-Wide Crowd Surge & Stampede Forecast
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/prediction/forecast" | ConvertTo-Json -Depth 4
```

### 7. Query Specific Zone Forecast & Time-To-Stampede (Sangam Nose)
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/prediction/forecast/GHAT_SANGAM_NOSE" | ConvertTo-Json -Depth 4
```

### 8. Compute Safest Evacuation Routes & Flow Split from Sangam Nose to Parade Ground
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/routing/evacuate" `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"source_zone_id": "GHAT_SANGAM_NOSE", "target_zone_id": "HOLDING_PARADE_GROUND", "evacuee_count": 5000, "allow_emergency_corridors": true}' | ConvertTo-Json -Depth 4
```

### 9. Fetch Live Tactical Ground Prescriptions & Choke Points
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/routing/prescriptions" | ConvertTo-Json -Depth 4
```

### 10. Run Full Platform Automated Test Suite (Phases 1, 2, 3, 4)
```powershell
py -3.11 -m pytest backend/tests -v
```

---

## 🖥️ Tactical Command Center Dashboard (Phase 4)

KumbhFlow AI v2.0 includes a comprehensive, browser-based **Real-Time Tactical Command Center Dashboard** served natively by FastAPI at:
👉 **`http://localhost:8000/dashboard`** *(or `http://localhost:8000/` in any browser)*

### Key Dashboard Capabilities:
1. **Interactive Leaflet Spatial GIS Map:**
   - Centered on the Prayagraj Triveni Sangam Confluence (`25.4280° N, 81.8850° E`).
   - Dynamic polygon sectors colored by live density ($\rho < 2.0$ green, $2.0-3.0$ amber, $3.0-4.0$ orange, $\ge 4.0$ flashing red stampede danger).
   - Directed corridors with Pontoon Bridge 1 & 2 indicators and congestion multipliers.
2. **Sub-Second Live Telemetry Feed:**
   - Real-time Server-Sent Events (SSE) stream (`/api/v1/telemetry/stream`) updating headcounts, velocities, and choke points with zero page reloads.
3. **Predictive Early Warning Panel:**
   - Multi-horizon forecasts ($T+5, T+15, T+30$ mins) and stampede probability gauge cards.
4. **Dynamic Evacuation Path Visualizer:**
   - Interactive origin/target selection, evacuee count configuration, and immediate on-map visual rendering of primary cyan paths and alternative split detours.
5. **Tactical Field Prescriptions:**
   - Automated police barricade orders, gate holding intervals, and ready-to-broadcast Public Address (PA) scripts.
6. **Scenario Stress-Testing Console:**
   - One-click triggers for `SHAHI_SNAN_SURGE`, `PONTOON_BRIDGE_BLOCKAGE`, `RAIN_STORM_SLOWDOWN`, and instant crowd surge injection into any sector.


