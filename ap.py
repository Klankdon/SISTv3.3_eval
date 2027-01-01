from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, Response
from fastapi.concurrency import run_in_threadpool
import cv2
import numpy as np
import psycopg2
import time
import os
from urllib.parse import quote_plus

MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(15 * 1024 * 1024)))  # 15 MB default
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


def _check_evaluation_gate_sync() -> None:
    database_url = build_database_url()
    try:
        conn = psycopg2.connect(database_url, connect_timeout=5)
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT value FROM system_metadata WHERE key = 'first_boot_epoch';"
                )
                row = cursor.fetchone()
                current_time = int(time.time())

                if row is None:
                    cursor.execute(
                        """
                        INSERT INTO system_metadata (key, value)
                        VALUES ('first_boot_epoch', %s)
                        ON CONFLICT (key) DO NOTHING;
                        """,
                        (str(current_time),),
                    )
                    conn.commit()
                    cursor.execute(
                        "SELECT value FROM system_metadata WHERE key = 'first_boot_epoch';"
                    )
                    row = cursor.fetchone()

                first_boot = int(row[0]) if row is not None else current_time
        finally:
            conn.close()

        if current_time > (first_boot + EVALUATION_WINDOW_SECONDS):
            raise HTTPException(
                status_code=403,
                detail="Evaluation Build Expired. Contact System Developer.",
            )
    except HTTPException:
        raise
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except psycopg2.Error:
        raise HTTPException(status_code=500, detail="Secure Sandbox Initialization Failure.")


async def enforce_dynamic_evaluation_gate() -> None:
    await run_in_threadpool(_check_evaluation_gate_sync)


app = FastAPI(title="V3 Core - Thinktank Sandbox")

HTML_INTERFACE = """<!DOCTYPE html>
<html>
<head>
    <title>V3 Core - Thinktank Sandbox</title>
    <style>
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #121214; color: #e1e1e6; max-width: 900px; margin: 40px auto; padding: 0 20px; }
        .box { border: 1px solid #29292e; background: #1c1c1f; padding: 24px; border-radius: 8px; margin-bottom: 20px; box-shadow: 0 4px 12px rgba(0,0,0,0.3); }
        .preview-container { display: flex; gap: 20px; margin-top: 20px; flex-wrap: wrap; }
        .preview-box { flex: 1; min-width: 300px; border: 1px dashed #444; padding: 10px; border-radius: 6px; text-align: center; background: #121214; }
        img { max-width: 100%; height: auto; border-radius: 4px; display: block; margin: 10px auto 0; box-shadow: 0 2px 8px rgba(0,0,0,0.5); }
        input[type="file"] { margin: 10px 0; }
        button { background: #ff4757; color: white; border: none; padding: 12px 24px; border-radius: 6px; cursor: pointer; font-weight: bold; font-size: 14px; transition: background 0.2s; }
        button:hover { background: #ff6b81; }
        h2 { margin-top: 0; color: #ffffff; }
        .status { margin-top: 15px; font-weight: bold; color: #ffa502; }
    </style>
</head>
<body>
    <h1>V3 Engine Core Staging Sandbox</h1>

    <div class="box">
        <h2>Ingest Target Canvas</h2>
        <input type="file" id="imageInput" accept="image/*"><br><br>
        <button type="button" onclick="processImage()">EXECUTE DECODE SWEEP</button>
        <div id="statusText" class="status">System Status: Idle</div>
    </div>

    <div class="preview-container">
        <div class="preview-box">
            <h3>Original Canvas Source</h3>
            <img id="sourceView" alt="Original Canvas Source" style="display:none;">
        </div>
        <div class="preview-box">
            <h3>Extracted Isolated Matrix</h3>
            <img id="resultView" alt="Extracted Isolated Matrix" style="display:none;">
        </div>
    </div>

    <script>
        document.getElementById("imageInput").onchange = function (evt) {
            const files = evt.target.files;
            if (FileReader && files && files.length) {
                const fr = new FileReader();
                fr.onload = function () {
                    const img = document.getElementById("sourceView");
                    img.src = fr.result;
                    img.style.display = "block";
                };
                fr.readAsDataURL(files[0]);
            }
        };

        async function processImage() {
            const fileInput = document.getElementById("imageInput");
            if (fileInput.files.length === 0) {
                alert("Please select an image file first.");
                return;
            }

            const status = document.getElementById("statusText");
            status.textContent = "System Status: Processing matrix arrays...";
            status.style.color = "#ffa502";

            const formData = new FormData();
            formData.append("file", fileInput.files[0]);

            try {
                const response = await fetch("/extract", {
                    method: "POST",
                    body: formData
                });

                if (!response.ok) {
                    let detail = `HTTP ${response.status}`;
                    try {
                        const errJson = await response.json();
                        if (errJson && errJson.detail) detail = errJson.detail;
                    } catch (_) {}
                    throw new Error(detail);
                }

                const blob = await response.blob();
                const resultUrl = URL.createObjectURL(blob);

                const resultImg = document.getElementById("resultView");
                resultImg.src = resultUrl;
                resultImg.style.display = "block";

                status.textContent = "System Status: Success. Channel isolated.";
                status.style.color = "#2ed573";
            } catch (err) {
                status.textContent = `System Status: ${err.message || "Core Processing Error"}`;
                status.style.color = "#ff4757";
                console.error(err);
            }
        }
    </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
async def serve_interface():
    await enforce_dynamic_evaluation_gate()
    return HTML_INTERFACE


@app.post("/extract")
async def extract_watermark(file: UploadFile = File(...)):
    await enforce_dynamic_evaluation_gate()

    contents = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(contents) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded image exceeds maximum allowed size.")

    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        raise HTTPException(status_code=400, detail="Invalid or corrupt image payload.")

    # Isolate the blue channel (OpenCV loads BGR) and run adaptive Gaussian thresholding
    target_channel = img[:, :, 0]
    isolated_matrix = cv2.adaptiveThreshold(
        target_channel,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        11,
        2,
    )

    ok, encoded_img = cv2.imencode(".png", isolated_matrix)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to encode extracted matrix image.")

    return Response(content=encoded_img.tobytes(), media_type="image/png")
