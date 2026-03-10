from flask import Flask, jsonify, request, Response
from google.oauth2 import service_account
from googleapiclient.discovery import build
import requests
import os
import json
import base64

app = Flask(__name__)

# Google Sheets Configuration
SHEET_ID = "1qqZL7ik0Z9CjBaqaY0pOjgT_fdISEKAthcV3rDtkQBw"
SHEET_NAME = "3. Client Table"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]

# UiPath Orchestrator Configuration (from Vercel environment variables)
UIPATH_CONFIG = {
    "orchestrator_url": os.getenv("UIPATH_ORCHESTRATOR_URL", ""),
    "identity_url": os.getenv("UIPATH_IDENTITY_URL", ""),
    "org_id": os.getenv("UIPATH_ORG_ID", ""),
    "client_id": os.getenv("UIPATH_CLIENT_ID", ""),
    "client_secret": os.getenv("UIPATH_CLIENT_SECRET", ""),
    "folder_id": os.getenv("UIPATH_FOLDER_ID", ""),
    "process_name": os.getenv("UIPATH_PROCESS_NAME", "")
}

# HTML Template (embedded for serverless)
HTML_TEMPLATE = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Create ASIN Search Term Ledger</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 50%, #0f3460 100%);
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }
        .container {
            background: rgba(255, 255, 255, 0.95);
            border-radius: 20px;
            padding: 50px;
            box-shadow: 0 25px 50px rgba(0, 0, 0, 0.3);
            max-width: 500px;
            width: 100%;
        }
        h1 { color: #1a1a2e; text-align: center; margin-bottom: 10px; font-size: 1.8rem; font-weight: 600; }
        .subtitle { color: #666; text-align: center; margin-bottom: 40px; font-size: 0.95rem; }
        .form-group { margin-bottom: 30px; }
        label { display: block; margin-bottom: 10px; color: #333; font-weight: 500; font-size: 0.95rem; }
        select {
            width: 100%;
            padding: 15px 20px;
            border: 2px solid #e0e0e0;
            border-radius: 12px;
            font-size: 1rem;
            color: #333;
            background-color: #fff;
            cursor: pointer;
            transition: all 0.3s ease;
            appearance: none;
            background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='%23333' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='6,9 12,15 18,9'%3E%3C/polyline%3E%3C/svg%3E");
            background-repeat: no-repeat;
            background-position: right 15px center;
            background-size: 20px;
        }
        select:hover { border-color: #0f3460; }
        select:focus { outline: none; border-color: #0f3460; box-shadow: 0 0 0 3px rgba(15, 52, 96, 0.1); }
        select:disabled { background-color: #f5f5f5; cursor: not-allowed; }
        button {
            width: 100%;
            padding: 18px 30px;
            background: linear-gradient(135deg, #0f3460 0%, #1a1a2e 100%);
            color: white;
            border: none;
            border-radius: 12px;
            font-size: 1.1rem;
            font-weight: 600;
            cursor: pointer;
            transition: all 0.3s ease;
        }
        button:hover:not(:disabled) { transform: translateY(-2px); box-shadow: 0 10px 30px rgba(15, 52, 96, 0.4); }
        button:disabled { background: #ccc; cursor: not-allowed; }
        .status { margin-top: 25px; padding: 15px 20px; border-radius: 10px; text-align: center; font-size: 0.95rem; display: none; }
        .status.loading { display: block; background: #e3f2fd; color: #1565c0; border: 1px solid #90caf9; }
        .status.success { display: block; background: #e8f5e9; color: #2e7d32; border: 1px solid #a5d6a7; }
        .status.error { display: block; background: #ffebee; color: #c62828; border: 1px solid #ef9a9a; }
        .loading-spinner {
            display: inline-block; width: 20px; height: 20px;
            border: 3px solid #90caf9; border-radius: 50%; border-top-color: #1565c0;
            animation: spin 1s ease-in-out infinite; margin-right: 10px; vertical-align: middle;
        }
        @keyframes spin { to { transform: rotate(360deg); } }
        .refresh-btn { background: transparent; color: #0f3460; border: 2px solid #0f3460; padding: 10px 20px; font-size: 0.9rem; margin-top: 15px; }
        .refresh-btn:hover:not(:disabled) { background: #0f3460; color: white; }
    </style>
</head>
<body>
    <div class="container">
        <h1>ASIN Search Term Ledger</h1>
        <p class="subtitle">Select a client to create their ASIN Search Term Ledger</p>
        <div class="form-group">
            <label for="clientSelect">Select Client</label>
            <select id="clientSelect" disabled><option value="">Loading clients...</option></select>
        </div>
        <button id="createBtn" disabled>Create ASIN Search Term Ledger</button>
        <button class="refresh-btn" id="refreshBtn" onclick="loadClients()">Refresh Client List</button>
        <div id="status" class="status"></div>
    </div>
    <script>
        const clientSelect = document.getElementById('clientSelect');
        const createBtn = document.getElementById('createBtn');
        const statusDiv = document.getElementById('status');
        const refreshBtn = document.getElementById('refreshBtn');

        async function loadClients() {
            clientSelect.disabled = true;
            createBtn.disabled = true;
            clientSelect.innerHTML = '<option value="">Loading clients...</option>';
            statusDiv.className = 'status';
            statusDiv.style.display = 'none';
            try {
                const response = await fetch('/api/clients');
                const data = await response.json();
                if (data.success) {
                    clientSelect.innerHTML = '<option value="">-- Select a Client --</option>';
                    data.clients.forEach(client => {
                        const option = document.createElement('option');
                        option.value = client;
                        option.textContent = client;
                        clientSelect.appendChild(option);
                    });
                    clientSelect.disabled = false;
                } else { throw new Error(data.error); }
            } catch (error) {
                clientSelect.innerHTML = '<option value="">Error loading clients</option>';
                showStatus('error', 'Error loading clients: ' + error.message);
            }
        }

        clientSelect.addEventListener('change', function() { createBtn.disabled = !this.value; });

        createBtn.addEventListener('click', async function() {
            const selectedClient = clientSelect.value;
            if (!selectedClient) return;
            createBtn.disabled = true;
            clientSelect.disabled = true;
            refreshBtn.disabled = true;
            showStatus('loading', '<span class="loading-spinner"></span>Starting job for ' + selectedClient + '...');
            try {
                const response = await fetch('/api/start-job', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ client_name: selectedClient })
                });
                const data = await response.json();
                if (data.success) { showStatus('success', 'Job started successfully for ' + selectedClient + '!'); }
                else { throw new Error(data.error); }
            } catch (error) { showStatus('error', 'Error: ' + error.message); }
            finally { clientSelect.disabled = false; createBtn.disabled = false; refreshBtn.disabled = false; }
        });

        function showStatus(type, message) {
            statusDiv.className = 'status ' + type;
            statusDiv.innerHTML = message;
            statusDiv.style.display = 'block';
        }

        document.addEventListener('DOMContentLoaded', loadClients);
    </script>
</body>
</html>'''


def get_google_sheets_service():
    """Create Google Sheets service using base64-encoded credentials from environment variable."""
    credentials_b64 = os.getenv("GOOGLE_CREDENTIALS_BASE64", "")

    if not credentials_b64:
        raise ValueError(
            "GOOGLE_CREDENTIALS_BASE64 environment variable not set. "
            "Please add your base64-encoded Google Service Account JSON."
        )

    # Decode base64 to get the JSON string
    credentials_json = base64.b64decode(credentials_b64).decode('utf-8')
    credentials_info = json.loads(credentials_json)
    credentials = service_account.Credentials.from_service_account_info(
        credentials_info, scopes=SCOPES
    )
    service = build("sheets", "v4", credentials=credentials)
    return service


def get_active_clients():
    """Fetch active clients from Google Sheets."""
    service = get_google_sheets_service()
    sheet = service.spreadsheets()

    result = sheet.values().get(
        spreadsheetId=SHEET_ID,
        range=f"'{SHEET_NAME}'"
    ).execute()

    values = result.get("values", [])
    if not values:
        return []

    headers = values[0]
    client_name_idx = None
    active_idx = None

    for i, header in enumerate(headers):
        header_lower = header.lower().strip()
        if "client name" in header_lower or header_lower == "client name":
            client_name_idx = i
        if header_lower == "active":
            active_idx = i

    if client_name_idx is None or active_idx is None:
        raise ValueError(f"Could not find required columns. Headers found: {headers}")

    active_clients = []
    for row in values[1:]:
        if len(row) > max(client_name_idx, active_idx):
            active_value = row[active_idx].strip().lower() if active_idx < len(row) else ""
            if active_value == "yes":
                client_name = row[client_name_idx].strip() if client_name_idx < len(row) else ""
                if client_name:
                    active_clients.append(client_name)

    return sorted(active_clients)


def get_uipath_access_token():
    """Step 1: Get access token from UiPath Cloud."""
    token_url = UIPATH_CONFIG["identity_url"]

    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    payload = {
        "grant_type": "client_credentials",
        "client_id": UIPATH_CONFIG["client_id"],
        "client_secret": UIPATH_CONFIG["client_secret"],
        "scope": "OR.Default OR.Execution OR.Jobs OR.Monitoring OR.Folders"
    }

    response = requests.post(token_url, data=payload, headers=headers)
    if response.status_code != 200:
        raise Exception(f"Token request failed: {response.text}")

    return response.json().get("access_token")


def get_release_key(access_token):
    """Step 2: Get Release Key by process name."""
    base_url = UIPATH_CONFIG["orchestrator_url"].rstrip("/")
    process_name = UIPATH_CONFIG["process_name"]
    releases_url = f"{base_url}/odata/Releases?$filter=Name eq '{process_name}'"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-UIPATH-OrganizationUnitId": str(UIPATH_CONFIG["folder_id"])
    }

    response = requests.get(releases_url, headers=headers)
    if response.status_code != 200:
        raise Exception(f"Releases request failed: {response.text}")

    data = response.json()
    releases = data.get("value", [])

    if not releases:
        raise ValueError(f"No release found for process: {process_name}")

    return releases[0].get("Key")


def start_uipath_job(client_name):
    """Step 3: Start a UiPath Orchestrator job."""
    if not all([UIPATH_CONFIG["orchestrator_url"], UIPATH_CONFIG["client_id"],
                UIPATH_CONFIG["client_secret"], UIPATH_CONFIG["process_name"]]):
        raise ValueError("UiPath configuration is incomplete.")

    access_token = get_uipath_access_token()
    release_key = get_release_key(access_token)

    base_url = UIPATH_CONFIG["orchestrator_url"].rstrip("/")
    jobs_url = f"{base_url}/odata/Jobs/UiPath.Server.Configuration.OData.StartJobs"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-UIPATH-OrganizationUnitId": str(UIPATH_CONFIG["folder_id"])
    }

    input_args = json.dumps({"in_strClientName": client_name})
    payload = {
        "startInfo": {
            "ReleaseKey": release_key,
            "RobotIds": [],
            "JobsCount": 1,
            "JobPriority": "Normal",
            "Strategy": "ModernJobsCount",
            "RuntimeType": "Unattended",
            "InputArguments": input_args
        }
    }

    response = requests.post(jobs_url, json=payload, headers=headers)
    if response.status_code not in [200, 201]:
        raise Exception(f"Job start failed ({response.status_code}): {response.text}")

    return response.json()


@app.route("/")
def index():
    return Response(HTML_TEMPLATE, mimetype='text/html')


@app.route("/api/clients")
def api_get_clients():
    try:
        clients = get_active_clients()
        return jsonify({"success": True, "clients": clients})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/start-job", methods=["POST"])
def api_start_job():
    try:
        data = request.get_json()
        client_name = data.get("client_name")

        if not client_name:
            return jsonify({"success": False, "error": "Client name is required"}), 400

        result = start_uipath_job(client_name)
        return jsonify({
            "success": True,
            "message": f"Job started successfully for client: {client_name}",
            "job_details": result
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# Vercel serverless handler
app = app
