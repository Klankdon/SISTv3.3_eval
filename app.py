import json
import os
import re
import time
from typing import Literal, Optional
from urllib.parse import quote_plus

import cv2
import numpy as np
import psycopg2
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

EVALUATION_WINDOW_SECONDS = 30 * 24 * 60 * 60  # Exactly 30 Days
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(25 * 1024 * 1024)))
_HEADER_SAFE_RE = re.compile(r"[^A-Za-z0-9._:-]")


def _sanitize_header_value(value: str, fallback: str = "unknown") -> str:
    cleaned = _HEADER_SAFE_RE.sub("_", (value or "").strip())[:128]
    return cleaned or fallback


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


def _is_locked_value(value: Optional[str]) -> bool:
    if not value:
        return False
    return value.strip().lower() in {"1", "true", "yes", "locked", "lock"}


def _purge_and_lock(cursor, conn, reason: str, telemetry: dict) -> None:
    """Audit, purge watermark records, and lock the evaluation sandbox."""
    print(f"[EVAL_GATE_LOCK] {reason} telemetry={json.dumps(telemetry)}", flush=True)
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
        with conn:
            with conn.cursor() as cursor:
                # Serialize gate evaluation across concurrent workers
                cursor.execute("SELECT pg_advisory_xact_lock(88341901);")

                # 1. PostgreSQL is the authoritative clock source
                cursor.execute("SELECT EXTRACT(EPOCH FROM NOW())::BIGINT;")
                db_now = int(cursor.fetchone()[0])
                sys_now = int(time.time())

                # 2. Check existing lock state explicitly
                cursor.execute(
                    "SELECT value FROM system_metadata WHERE key = 'system_locked';"
                )
                lock_row = cursor.fetchone()
                if lock_row is not None and _is_locked_value(lock_row[0]):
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
                    cursor.execute(
                        "SELECT value FROM system_metadata WHERE key = 'first_boot_epoch';"
                    )
                    first_boot = int(cursor.fetchone()[0])
                else:
                    first_boot = int(row[0])

                # 4. Monotonic rollback check against authoritative DB/host clocks only
                # client_epoch is never allowed to trigger a destructive lock.
                cursor.execute(
                    "SELECT value FROM system_metadata WHERE key = 'last_run_epoch';"
                )
                last_row = cursor.fetchone()
                if last_row is not None:
                    last_run = int(last_row[0])
                    if db_now < last_run or sys_now < last_run:
                        _purge_and_lock(
                            cursor,
                            conn,
                            f"clock_rollback_at_{db_now}",
                            {
                                "db_now": db_now,
                                "sys_now": sys_now,
                                "last_run": last_run,
                                "client_epoch": client_epoch,
                            },
                        )
                        raise HTTPException(
                            status_code=403,
                            detail="Clock tampering detected. Records purged and system locked.",
                        )

                # 5. Advance last_run_epoch
                cursor.execute(
                    """
                    INSERT INTO system_metadata (key, value)
                    VALUES ('last_run_epoch', %s)
                    ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;
                    """,
                    (str(db_now),),
                )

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


class EnterpriseConnectorConfig(BaseModel):
    identity_number: str = Field(..., min_length=1, max_length=128)
    target_density: float = Field(0.002, ge=0.0, le=1.0)
    processing_mode: Literal["png"] = "png"
    client_epoch: Optional[int] = None


@app.post("/bake")
async def automated_bake_gateway(
    file: UploadFile = File(...),
    connector_config: str = Form(...),
):
    try:
        config_data = json.loads(connector_config)
        if not isinstance(config_data, dict):
            raise ValueError("connector_config must be a JSON object")
        cfg = EnterpriseConnectorConfig(**config_data)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Malformed platform JSON configuration payload: {exc}",
        )

    enforce_dynamic_evaluation_gate(client_epoch=cfg.client_epoch)

    contents = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Upload exceeds maximum allowed size ({MAX_UPLOAD_BYTES} bytes).",
        )

    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(
            status_code=400,
            detail="Corrupt or unreadable image stream payload.",
        )

    # [THE STATELESS ENCODING PIPELINE]
    output_array = img.copy()
    ok, encoded_img = cv2.imencode(".png", output_array)
    if not ok:
        raise HTTPException(
            status_code=500,
            detail="Failed to encode output PNG.",
        )

    return Response(
        content=encoded_img.tobytes(),
        media_type="image/png",
        headers={
            "X-V3-Engine-Status": "Active-Sandbox",
            "X-Associated-Identity": _sanitize_header_value(cfg.identity_number),
            "X-Processing-Protocol": _sanitize_header_value(cfg.processing_mode, "png"),
        },
    )


@app.get("/health")
def system_health_ping():
    # Read-only liveness/DB check; never mutates epochs or triggers purges.
    database_url = build_database_url()
    conn = None
    try:
        conn = psycopg2.connect(database_url, connect_timeout=3)
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1;")
            cursor.fetchone()
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "sandbox_environment": "db_unreachable"},
        )
    finally:
        if conn is not None:
            conn.close()

    return JSONResponse(
        status_code=200,
        content={"status": "online", "sandbox_environment": "active"},
    )
