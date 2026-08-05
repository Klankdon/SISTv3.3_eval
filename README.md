# Steganographic Watermark Core Engine (V3.3) 
rebranding to Steganographic Inversion Security Tool (SIST)

### Enterprise Evaluation Sandbox Ecosystem

This repository contains the standalone, containerized evaluation sandbox for the V3.3 Steganographic Watermark Core Engine. It is structured as a dual-layer platform deployment optimized for high-throughput automated asset protection pipeline testing.

---

## 🏗️ System Architecture & Interfaces

The cluster initializes two isolated application environments driven by a shared, stateful relational database tracking ledger:

*   **Layer 1: Automated Gateway Sandbox (Port 8000)**
    *   **Core Router:** `/bake` (PostgreSQL Transactional Interface)
    *   **Protocol:** Stateless JSON-Connector webhook receiver. Ingests raw asset binary streams alongside metadata blocks to inject proprietary channel-space matrix delta layers natively with zero local storage liability.
*   **Layer 2: Thinktank Interface Sandbox (Port 8001)**
    *   **Core Router:** `/` (Interactive Web UI) & `/extract` (Processing Sweep)
    *   **Protocol:** Native extraction portal featuring Adaptive Gaussian separation to filter local asset details and isolate hidden blue matrix channel security indicators dynamically.

---

## 🔒 Evaluation Trial & Safeguards

This software build is distributed under a **Software Evaluation License** for platform compatibility auditing. 

*   **Dynamic Expiration Gate:** Upon the initial execution of the Docker Compose cluster, the infrastructure layer permanently commits a stateful first-boot timestamp directly into the localized PostgreSQL data volume. 
*   **30-Day Window:** The core execution routers implement a strict mathematical relative countdown loop. Following exactly 30 days from the initial boot metadata stamp, execution gates will enforce a hard halt, returning an HTTP 403 restriction.
*   **Data Persistence:** The evaluation tracking layer persists across local container lifecycles, reboots, and cluster down-cycles via explicit Docker storage volume mapping.

---

## 🚀 Quick Start Onboarding

### 1. Prerequisites
Ensure your local or staging environment has the following runtimes installed:
*   Docker Engine (v20.10+)
*   Docker Compose (v2.0+)

  ---

### 2. Environment Setup
Clone the example environment configuration template to initialize your infrastructure network credentials:

Bash
cp .env.example .env
(Open the newly created .env file and assign secure string placeholders for your local database and administration portal passwords).

---

###-3. Initialize the Stack
Execute the automated multi-container build sequence to initialize the PostgreSQL tracking schemas, index lookups, and Python application daemons simultaneously:

Bash
docker compose up --build -d

---

###-4. Verify Cluster Health
Once the container layout reports healthy initialization statuses, verify the runtime gateway connectivity:

Bash
curl -X GET http://localhost:8000/health

---

📜 Dual-Licensing & Commercial Evaluation Terms
This repository is dual-licensed under the following frameworks:

*Open Source Track (AGPLv3): This repository is publicly governed by the GNU Affero General Public License v3.0. Any modification, network distribution, or integration into a hosted platform requires the full disclosure of your platform's source code under the same copyleft terms.

*Enterprise Evaluation Track (Commercial Sandbox): For enterprise entities conducting a standard architectural or technical compatibility audit, a 30-Day Commercial Evaluation Sandbox License is granted under the following conditions:

Scope: Usage is strictly limited to an isolated, non-production staging or local sandbox environment.

Duration: The evaluation license remains valid for exactly 30 days from the initial launch of the local infrastructure cluster container runtime.

Restrictions: Unauthorized redistribution, packaging out-of-network, or production deployment without an executed proprietary commercial license buyout is strictly prohibited.

**For inquiries regarding custom commercial licensing, proprietary enterprise buyouts, or volume production deployment keys, please contact the author directly.
jmcgehee@zohomail.com 
