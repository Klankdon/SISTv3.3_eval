from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import HTMLResponse, Response
import cv2
import numpy as np
import psycopg2
import time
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
        
        # Enforce the 30-day mathematical limit
        if current_time > (first_boot + EVALUATION_WINDOW_SECONDS):
            raise HTTPException(status_code=403, detail="Evaluation Build Expired. Contact System Developer.")
            
    except psycopg2.Error:
        # If the database isn't ready or accessible, lock execution by default
        raise HTTPException(status_code=500, detail="Secure Sandbox Initialization Failure.")

app = FastAPI()

HTML_INTERFACE = """
<!DOCTYPE html>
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
        <button onclick="processImage()">EXECUTE DECODE SWEEP</button>
        <div id="statusText" class="status">System Status: Idle</div>
    </div>

    <div class="preview-container">
        <div class="preview-box">
            <h3>Original Canvas Source</h3>
            <img id="sourceView" src="" style="display:none;">
        </div>
        <div class="preview-box">
            <h3>Extracted Isolated Matrix</h3>
            <img id="resultView" src="" style="display:none;">
        </div>
    </div>

    <script>
        document.getElementById('imageInput').onchange = function (evt) {
            var tgt = evt.target, files = tgt.files;
            if (FileReader && files && files.length) {
                var fr = new FileReader();
                fr.onload = function () {
                    var img = document.getElementById('sourceView');
                    img.src = fr.result;
                    img.style.display = 'block';
                }
                fr.readAsDataURL(files[0]);
            }
        }

        async function processImage() {
            const fileInput = document.getElementById('imageInput');
            if (fileInput.files.length === 0) {
                alert('Please select an image file first.');
                return;
            }

            const status = document.getElementById('statusText');
            status.textContent = 'System Status: Processing matrix arrays...';
            status.style.color = '#ffa502';

            const formData = new FormData();
            formData.append("file", fileInput.files[0]);

            try {
                const response = await fetch("/extract", {
                    method: "POST",
                    body: formData
                });

                if (!response.ok) throw new Error("API Execution Failure");

                const blob = await response.blob();
                const resultUrl = URL.createObjectURL(blob);
                
                const resultImg = document.getElementById('resultView');
                resultImg.src = resultUrl;
                resultImg.style.display = 'block';
                
                status.textContent = 'System Status: Success. Channel isolated.';
                status.style.color = '#2ed573';
            } catch (err) {
                status.textContent = 'System Status: Core Processing Error';
                status.style.color = '#ff4757';
                console.error(err);
            }
        }
    </script>
</body>
</html>
"""

@app.get("/", response_class=HTMLResponse)
def serve_interface():
    enforce_dynamic_evaluation_gate() # <--- FIXED: Linked to the dynamic db gate
    return HTML_INTERFACE

@app.post("/extract")
async def extract_watermark(file: UploadFile = File(...)):
    enforce_dynamic_evaluation_gate()  # <--- FIXED: Linked to the dynamic db gate
    
    contents = await file.read() # <--- FIXED: Spliced text removed
    nparr = np.frombuffer(contents, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if img is None:
        raise HTTPException(status_code=400, detail="Invalid or corrupt image payload.")
    
    # Isolate the target blue matrix channel natively
    target_channel = img[:, :, 0]
    
    # Run Adaptive Gaussian separation to filter out local image details
    isolated_matrix = cv2.adaptiveThreshold(
        target_channel,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        11,
        2
    )
    
    _, encoded_img = cv2.imencode(".png", isolated_matrix)
    return Response(content=encoded_img.tobytes(), media_type="image/png")
