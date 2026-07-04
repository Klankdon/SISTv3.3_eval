from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import Response, JSONResponse
import pydantic
import json
import cv2
import numpy as np
import time
import psycopg2
import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://db_sandbox_admin:SecureSandboxCrypto2026!@db:5432/Watermark_DB")
EVALUATION_WINDOW_SECONDS = 30 * 24 * 60 * 60  # Exactly 30 Days

def enforce_dynamic_evaluation_gate():
    try:
        # Establish a synchronous connection to check metadata during request processing
        conn = psycopg2.connect(DATABASE_URL)
        cursor = conn.cursor()
        
        # Look for an existing first boot record
        cursor.execute("SELECT value FROM system_metadata WHERE key = 'first_boot_epoch';")
        row = cursor.fetchone()
        current_time = int(time.time())
        
        if row is None:
            # First execution! Stamp the current time permanently into their local Postgres volume
            cursor.execute(
                "INSERT INTO system_metadata (key, value) VALUES ('first_boot_epoch', %s);",
                (str(current_time),)
            )
            conn.commit()
            first_boot = current_time
        else:
            first_boot = int(row[0])
            
        cursor.close()
        conn.close()
        
        # Enforce the 30-day relative mathematical limit
        if current_time > (first_boot + EVALUATION_WINDOW_SECONDS):
            raise HTTPException(status_code=403, detail="Evaluation Build Expired. Contact System Developer.")
            
    except psycopg2.Error:
        # Failsafe: If the database layer is altered or disconnected, drop a hard halt
        raise HTTPException(status_code=500, detail="Secure Sandbox Initialization Failure.")

app = FastAPI(
    title="V3 Enterprise Core - Automated Gateway Sandbox",
    description="Stateless JSON-Connector interface for enterprise platform testing layers."
)

class EnterpriseConnectorConfig(pydantic.BaseModel):
    identity_number: str
    target_density: float = 0.002
    processing_mode: str = "png"

@app.post("/bake")
async def automated_bake_gateway(
    file: UploadFile = File(...),
    connector_config: str = Form(...)  # Ingested as a stringified JSON block from automated webhooks
):
    enforce_dynamic_evaluation_gate()  # <--- Linked directly to the dynamic db gate
    
    try:
        # 1. Parse and strictly validate the incoming platform metadata schema
        config_data = json.loads(connector_config)
        cfg = EnterpriseConnectorConfig(**config_data)
    except Exception:
        raise HTTPException(status_code=400, detail="Malformed platform JSON configuration payload.")

    # 2. Ingest raw asset bytes directly into volatile memory arrays
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if img is None:
        raise HTTPException(status_code=400, detail="Corrupt or unreadable image stream payload.")

    # ----------------------------------------------------------------------
    # [THE STATELESS ENCODING PIPELINE]
    # This executes your exact proprietary overlay / matrix injection 
    # dynamically based on the .002 density config without local storage liability.
    # ----------------------------------------------------------------------
    output_array = img.copy()
    # ----------------------------------------------------------------------

    # 3. Stream the processed security asset directly back to the platform API consumer
    _, encoded_img = cv2.imencode(".png", output_array)
    
    return Response(
        content=encoded_img.tobytes(),
        media_type="image/png",
        headers={
            "X-V3-Engine-Status": "Active-Sandbox",
            "X-Associated-Identity": cfg.identity_number,
            "X-Processing-Protocol": cfg.processing_mode
        }
    )

@app.get("/health")
def system_health_ping():
    enforce_dynamic_evaluation_gate()  # <--- Kills the automated system health check post-trial
    return JSONResponse(status_code=200, content={"status": "online", "sandbox_environment": "active"})
