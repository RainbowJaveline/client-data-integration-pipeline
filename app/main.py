from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from app import db, pipeline, readers

@asynccontextmanager
async def lifespan(app):
    db.init_db()
    yield

app = FastAPI(title="Client Data Integration Pipeline", lifespan=lifespan)

@app.post("/upload")
def upload(file: UploadFile = File(...)):
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ("csv","json"):
        raise HTTPException(status_code=400, detail="Unsupported file type. Upload .csv or .json")

    raw = file.file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400 , detail="file must be UTF-8 encoded")

    try:
        rows = readers.read_csv(text) if ext == "csv" else readers.read_json(text) 
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return pipeline.run(filename, ext, rows)


@app.get("/records")
def list_records(
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    platform: Optional[str] = None,
    city: Optional[str] = None,
):
    return db.fetch_records(limit , offset , platform , city)

@app.get("/errors")
def list_errors(upload_id: Optional[int] = None):
    return db.fetch_errors(upload_id)