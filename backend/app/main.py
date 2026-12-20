# backend/app/main.py — PART 1
from fastapi import FastAPI, BackgroundTasks, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from typing import Literal
import uuid
import os
import sqlite3
import sys
import urllib.request

# --- BULLETPROOF PATH INJECTION ---
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
if CURRENT_DIR not in sys.path:
    sys.path.insert(0, CURRENT_DIR)
# backend/app/main.py — PART 2 (DATABASE UPDATED)
app = FastAPI(title="MIZIZI Local API")

# Setup local file asset tracking routes
storage_dir = os.path.join(CURRENT_DIR, "storage")
os.makedirs(storage_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=storage_dir), name="static")

# Define permanent local SQLite file database configurations
DB_PATH = os.path.join(CURRENT_DIR, "mizizi.db")

def init_db():
    """Creates the local database file and the updated jobs table if they don't exist yet."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            prompt TEXT NOT NULL,
            status TEXT NOT NULL,
            aspect_ratio TEXT DEFAULT '16:9',
            resolution TEXT DEFAULT '1024x576',
            steps INTEGER DEFAULT 20,
            seed INTEGER DEFAULT -1,
            engine_mode TEXT DEFAULT 'MOCK',
            video_path TEXT,
            error_message TEXT
        )
    """)
    conn.commit()
    conn.close()

init_db()


# backend/app/main.py — PART 3 (SCHEMA MAPPING UPDATED)
from mock_engine import generate_video_mock
from comfy_adapter import generate_video_via_comfy

class GenerationRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    aspect_ratio: str = Field(default="16:9", max_length=16)
    resolution: str = Field(default="1024x576", max_length=16)
    steps: int = Field(default=20, ge=1, le=100)
    seed: int = -1
    engine_mode: Literal["MOCK", "LIVE"] = "MOCK"

def is_comfyui_online(address="http://127.0.0.1:8188"):
    """Quickly pings your local ComfyUI app port to see if it's awake."""
    try:
        with urllib.request.urlopen(address, timeout=1.0) as response:
            return response.status == 200
    except Exception:
        return False


# backend/app/main.py — PART 4 (RESOLUTION PIPELINE PASSTHROUGH)
def run_ai_job_in_background(job_id: str, prompt: str, steps: int, seed: int, engine_mode: str, resolution: str):
    """Dynamically routes background generation tasks, supplying custom frame layouts into adapters."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    cursor.execute("UPDATE jobs SET status = 'PROCESSING' WHERE id = ?", (job_id,))
    conn.commit()
    
    try:
        if engine_mode == "LIVE":
            if not is_comfyui_online():
                raise RuntimeError("Live engine unavailable")
            result = generate_video_via_comfy(prompt, steps, seed, job_id, resolution)
        else:
            result = generate_video_mock(prompt, job_id)
    except Exception:
        result = {"status": "FAILED", "video_path": None, "error_message": "Generation failed or engine unavailable"}

    # Persist the actual engine result

    
    cursor.execute("""
        UPDATE jobs 
        SET status = ?, video_path = ?, error_message = ? 
        WHERE id = ?
    """, (result["status"], result["video_path"], result["error_message"], job_id))
    
    conn.commit()
    conn.close()



# backend/app/main.py — PART 5
@app.get("/", response_class=HTMLResponse)
def read_root():
    """Serves the front-end web dashboard UI page cleanly."""
    template_path = os.path.join(CURRENT_DIR, "templates", "index.html")
    with open(template_path, "r", encoding="utf-8") as f:
        return f.read()

@app.post("/api/generate")
def create_generation_job(request: GenerationRequest, background_tasks: BackgroundTasks):
    """Saves a new job with parameters to the local SQLite database and triggers the background task."""
    import re
    match = re.fullmatch(r"([1-9][0-9]{1,3})x([1-9][0-9]{1,3})", request.resolution)
    if not match or any(int(n) > 2048 for n in match.groups()):
        raise HTTPException(status_code=400, detail="Invalid resolution")
    job_id = str(uuid.uuid4())
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO jobs (id, prompt, status, aspect_ratio, resolution, steps, seed, engine_mode, video_path, error_message)
        VALUES (?, ?, 'QUEUED', ?, ?, ?, ?, ?, NULL, NULL)
    """, (job_id, request.prompt, request.aspect_ratio, request.resolution, request.steps, request.seed, request.engine_mode))
    conn.commit()
    conn.close()
    
    background_tasks.add_task(run_ai_job_in_background, job_id, request.prompt, request.steps, request.seed, request.engine_mode, request.resolution)
    return {"message": "Job successfully queued", "job_id": job_id, "status": "QUEUED"}


# backend/app/main.py — PART 6
@app.get("/api/jobs")
def get_all_jobs():
    """Fetches every single generation job saved in the history database matrix with configuration info."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, prompt, status, video_path, aspect_ratio, steps, seed, engine_mode FROM jobs ORDER BY rowid DESC LIMIT 200")
    rows = cursor.fetchall()
    conn.close()
    
    return [
        {
            "id": r[0], "prompt": r[1], "status": r[2], "video_path": r[3],
            "aspect_ratio": r[4], "steps": r[5], "seed": r[6], "engine_mode": r[7]
        }
        for r in rows
    ]

@app.get("/api/jobs/{job_id}")
def get_job_status(job_id: str):
    """Reads a singular highly targeted generation job state row straight from the database."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id, prompt, status, video_path, error_message, aspect_ratio, steps, seed, engine_mode FROM jobs WHERE id = ?", (job_id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="Job not found")
        
    return {
        "id": row[0], "prompt": row[1], "status": row[2], "video_path": row[3], "error_message": row[4],
        "aspect_ratio": row[5], "steps": row[6], "seed": row[7], "engine_mode": row[8]
    }


# backend/app/main.py — PART 7
@app.delete("/api/jobs/{job_id}")
def delete_generation_job(job_id: str):
    """Permanently purges a specific history entry row from the sqlite database configuration."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM jobs WHERE id = ?", (job_id,))
    if not cursor.fetchone():
        conn.close()
        raise HTTPException(status_code=404, detail="Job not found")
    cursor.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    conn.commit()
    conn.close()
    return {"message": "Job successfully deleted", "job_id": job_id}
