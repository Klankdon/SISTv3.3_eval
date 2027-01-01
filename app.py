from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import Response, JSONResponse
import pydantic
import json
import cv2
import numpy as np
import time
import psycopg2
import os
from typing import Optional
from urllib.parse import quote_plus

EVALUATION_WINDOW_SECONDS = 30 * 24 * 60 * 60  # Exactly 30 Days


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


def _purge_and_lock(cursor, conn, reason: str) -> None:
    """Purge watermark records and permanently lock the evaluation sandbox."""
    cursor.execute("TRUNCATE TABLE watermark_logs;")
    cursor.execute(
        """
        INSERT INTO system_metadata (key, value)
        VALUES ('system_locked', %s)
        ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;
        """,
        (reason,),
    )
    conn.commit()


def enforce_dynamic_evaluation_gate(client_epoch: Optional[int] = None) -> int:
    database_url = build_database_url()
    conn = None
    try:
        conn = psycopg2.connect(database_url, connect_timeout=5)
        with conn.cursor() as cursor:
            # 1. PostgreSQL is the authoritative clock source
            cursor.execute("SELECT EXTRACT(EPOCH FROM NOW())::BIGINT;")
            db_now = int(cursor.fetchone()[0])
            sys_now = int(time.time())

            # 2. Check existing lock state
            cursor.execute(
                "SELECT value FROM system_metadata WHERE key = 'system_locked';"
            )
            if cursor.fetchone() is not None:
                raise HTTPException(
                    status_code=403,
                    detail="Sandbox permanently locked due to clock/tamper violation.",
                )

            # 3. Load or initialize first_boot_epoch
            cursor.execute(
                "SELECT value FROM system_metadata WHERE key = 'first_boot_epoch';"
            )
            row = cursor.fetchone()
            if row is None:
                cursor.execute(
                    """
                    INSERT INTO system_metadata (key, value)
                    VALUES ('first_boot_epoch', %s)
                    ON CONFLICT (key) DO NOTHING;
                    """,
                    (str(db_now),),
                )
                conn.commit()
                cursor.execute(
                    "SELECT value FROM system_metadata WHERE key = 'first_boot_epoch';"
                )
                first_boot = int(cursor.fetchone()[0])
            else:
                first_boot = int(row[0])

            # 4. Monotonic rollback check against last_run_epoch
            cursor.execute(
                "SELECT value FROM system_metadata WHERE key = 'last_run_epoch';"
            )
            last_row = cursor.fetchone()
            if last_row is not None:
                last_run = int(last_row[0])
                rollback_detected = (
                    db_now < last_run
                    or sys_now < last_run
                    or (client_epoch is not None and client_epoch < last_run)
                )
                if rollback_detected:
                    _purge_and_lock(cursor, conn, f"clock_rollback_at_{db_now}")
                    raise HTTPException(
                        status_code=403,
                        detail="Clock tampering detected. Records purged and system locked.",
                    )

            # 5. Update last_run_epoch to the latest authoritative DB timestamp
            cursor.execute(
                """
                INSERT INTO system_metadata (key, value)
                VALUES ('last_run_epoch', %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;
                """,
                (str(db_now),),
            )
            conn.commit()

            # 6. Enforce 30-day evaluation window using DB time
            if db_now > (first_boot + EVALUATION_WINDOW_SECONDS):
                raise HTTPException(
                    status_code=403,
                    detail="Evaluation Build Expired. Contact System Developer.",
                )

            return db_now

    except HTTPException:
        raise
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except psycopg2.Error:
        raise HTTPException(
            status_code=500,
            detail="Secure Sandbox Initialization Failure.",
        )
    finally:
        if conn is not None:
            conn.close()


app = FastAPI(
    title="V3 Enterprise Core - Automated Gateway Sandbox",
    description="Stateless JSON-Connector interface for enterprise platform testing layers.",
)


class EnterpriseConnectorConfig(pydantic.BaseModel):
    identity_number: str
    target_density: float = 0.002
    processing_mode: str = "png"
    client_epoch: Optional[int] = None


@app.post("/bake")
async def automated_bake_gateway(
    file: UploadFile = File(...),
    connector_config: str = Form(...),
):
    try:
        config_data = json.loads(connector_config)
        cfg = EnterpriseConnectorConfig(**config_data)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Malformed platform JSON configuration payload.",
        )

    # Validate DB clock, lock state, and client/system timestamps before processing
    enforce_dynamic_evaluation_gate(client_epoch=cfg.client_epoch)

    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        raise HTTPException(
            status_code=400,
            detail="Corrupt or unreadable image stream payload.",
        )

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
