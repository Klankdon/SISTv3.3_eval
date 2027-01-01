from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import Response, JSONResponse
import pydantic
import json
import cv2
import numpy as np
import time
import psycopg2
import os
from urllib.parse import quote_plus


def build_database_url() -> str:
    explicit_url = os.getenv("DATABASE_URL")
    if explicit_url:
        return explicit_url

    user = os.getenv("POSTGRES_USER")
    password = os.getenv("POSTGRES_PASSWORD")
    db_name = os.getenv("POSTGRES_DB")
    host = os.getenv("POSTGRES_HOST", "db")
    port = os.getenv("POSTGRES_PORT", "5432")

    if not all([user, password, db_name]):
        raise RuntimeError(
            "Missing required PostgreSQL env vars: set DATABASE_URL or "
            "POSTGRES_USER, POSTGRES_PASSWORD, and POSTGRES_DB."
        )

    return f"postgresql://{quote_plus(user)}:{quote_plus(password)}@{host}:{port}/{db_name}"


EVALUATION_WINDOW_SECONDS = 30 * 24 * 60 * 60  # Exactly 30 Days


def enforce_dynamic_evaluation_gate():
    database_url = build_database_url()
    try:
        conn = psycopg2.connect(database_url)
        cursor = conn.cursor()

        cursor.execute("SELECT value FROM system_metadata WHERE key = 'first_boot_epoch';")
        row = cursor.fetchone()
        current_time = int(time.time())

        if row is None:
            cursor.execute(
                "INSERT INTO system_metadata (key, value) VALUES ('first_boot_epoch', %s);",
                (str(current_time),),
            )
            conn.commit()
            first_boot = current_time
        else:
            first_boot = int(row[0])

        cursor.close()
        conn.close()

        if current_time > (first_boot + EVALUATION_WINDOW_SECONDS):
            raise HTTPException(
                status_code=403,
                detail="Evaluation Build Expired. Contact System Developer.",
            )

    except HTTPException:
        raise
    except psycopg2.Error:
        raise HTTPException(status_code=500, detail="Secure Sandbox Initialization Failure.")


app = FastAPI(
    title="V3 Enterprise Core - Automated Gateway Sandbox",
    description="Stateless JSON-Connector interface for enterprise platform testing layers.",
)


class EnterpriseConnectorConfig(pydantic.BaseModel):
    identity_number: str
    target_density: float = 0.002
    processing_mode: str = "png"


@app.post("/bake")
async def automated_bake_gateway(
    file: UploadFile = File(...),
    connector_config: str = Form(...),
):
    enforce_dynamic_evaluation_gate()

    try:
        config_data = json.loads(connector_config)
        cfg = EnterpriseConnectorConfig(**config_data)
    except Exception:
        raise HTTPException(status_code=400, detail="Malformed platform JSON configuration payload.")

    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        raise HTTPException(status_code=400, detail="Corrupt or unreadable image stream payload.")

    # [THE STATELESS ENCODING PIPELINE]
    output_array = img.copy()

    _, encoded_img = cv2.imencode(".png", output_array)

    return Response(
        content=encoded_img.tobytes(),
        media_type="image/png",
        headers={
            "X-V3-Engine-Status": "Active-Sandbox",
            "X-Associated-Identity": cfg.identity_number,
            "X-Processing-Protocol": cfg.processing_mode,
        },
    )


@app.get("/health")
def system_health_ping():
    enforce_dynamic_evaluation_gate()
    return JSONResponse(
        status_code=200,
        content={"status": "online", "sandbox_environment": "active"},
    )
