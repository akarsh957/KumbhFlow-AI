import os
import sys
import uvicorn

# Ensure backend directory is in Python path
backend_dir = os.path.join(os.path.dirname(__file__), "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

if __name__ == "__main__":
    print("=" * 70)
    print(">> Starting KumbhFlow AI v2.0 Platform Server")
    print(">> Location: Prayagraj Sangam Confluence (EPSG:4326)")
    print(">> Swagger Docs: http://localhost:8000/docs")
    print(">> SSE Stream:   http://localhost:8000/api/v1/telemetry/stream")
    print("=" * 70)
    uvicorn.run(
        "app.main:app",
        app_dir=backend_dir,
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
