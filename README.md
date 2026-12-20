# MIZIZI — Video generation prototype

## Architecture
```mermaid
flowchart LR
 UI[HTML interface] --> API[FastAPI]
 API --> BG[Background job]
 BG --> M[Mock engine]
 BG --> C[ComfyUI adapter]
 API --> DB[SQLite]
 BG --> S[Local storage]
```

## Actual selected tree
```text
MIZIZI/
  backend/app/
    main.py
    comfy_adapter.py
    mock_engine.py
    mizizi.db
    __pycache__/
    storage/
    templates/
  python
  README.md
```
## API
GET /, GET /api/jobs, GET /api/jobs/{job_id}, POST /api/generate, DELETE /api/jobs/{job_id}. ComfyUI availability probe defaults to loopback port 8188.

## Local setup and audit
No dependency manifest found in inspected tree. Create an isolated Python environment, install FastAPI and Uvicorn, review dependencies and database/storage paths, then from backend/app run python -m uvicorn main:app --host 127.0.0.1 --port 8000. This command is proposed, not tested. Review job authorization, resource limits, path safety and tracked database/cache/storage before deployment. Mock output is not proof of real generation. No verified public URL or screenshots. No runtime tests or code changes.
