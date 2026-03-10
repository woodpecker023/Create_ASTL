from flask import Flask, render_template, jsonify, request
from google.oauth2 import service_account
from googleapiclient.discovery import build
import requests
import os
import json
import logging
from dotenv import load_dotenv

load_dotenv()

# Set up logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Google Sheets Configuration
SHEET_ID = "1qqZL7ik0Z9CjBaqaY0pOjgT_fdISEKAthcV3rDtkQBw"
SHEET_NAME = "3. Client Table"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]

# UiPath Orchestrator Configuration
UIPATH_CONFIG = {
    "orchestrator_url": os.getenv("UIPATH_ORCHESTRATOR_URL", ""),
    "identity_url": os.getenv("UIPATH_IDENTITY_URL", ""),
    "org_id": os.getenv("UIPATH_ORG_ID", ""),
    "client_id": os.getenv("UIPATH_CLIENT_ID", ""),
    "client_secret": os.getenv("UIPATH_CLIENT_SECRET", ""),
    "folder_id": os.getenv("UIPATH_FOLDER_ID", ""),
    "process_name": os.getenv("UIPATH_PROCESS_NAME", "")
}


def get_google_sheets_service():
    """Create and return Google Sheets service using service account credentials."""
    credentials_path = os.path.join(os.path.dirname(__file__), "credentials.json")

    if not os.path.exists(credentials_path):
        raise FileNotFoundError(
            "credentials.json not found. Please place your Google Service Account JSON file "
            "in the application directory and rename it to 'credentials.json'"
        )

    credentials = service_account.Credentials.from_service_account_file(
        credentials_path, scopes=SCOPES
    )
    service = build("sheets", "v4", credentials=credentials)
    return service


def get_active_clients():
    """Fetch active clients from Google Sheets."""
    try:
        service = get_google_sheets_service()
        sheet = service.spreadsheets()

        # Get all data from the sheet
        result = sheet.values().get(
            spreadsheetId=SHEET_ID,
            range=f"'{SHEET_NAME}'"
        ).execute()

        values = result.get("values", [])

        if not values:
            return []

        # First row is header
        headers = values[0]

        # Find column indices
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

        # Filter active clients
        active_clients = []
        for row in values[1:]:  # Skip header row
            if len(row) > max(client_name_idx, active_idx):
                active_value = row[active_idx].strip().lower() if active_idx < len(row) else ""
                if active_value == "yes":
                    client_name = row[client_name_idx].strip() if client_name_idx < len(row) else ""
                    if client_name:
                        active_clients.append(client_name)

        return sorted(active_clients)

    except FileNotFoundError as e:
        raise e
    except Exception as e:
        raise Exception(f"Error fetching clients from Google Sheets: {str(e)}")


def get_uipath_access_token():
    """Step 1: Get access token from UiPath Cloud using client_credentials grant."""
    token_url = UIPATH_CONFIG["identity_url"]

    headers = {
        "Content-Type": "application/x-www-form-urlencoded"
    }

    payload = {
        "grant_type": "client_credentials",
        "client_id": UIPATH_CONFIG["client_id"],
        "client_secret": UIPATH_CONFIG["client_secret"],
        "scope": "OR.Default OR.Execution OR.Jobs OR.Monitoring OR.Folders"
    }

    logger.debug(f"Step 1: Getting access token from: {token_url}")
    response = requests.post(token_url, data=payload, headers=headers)
    logger.debug(f"Token response status: {response.status_code}")

    if response.status_code != 200:
        logger.error(f"Token request failed: {response.text}")
        response.raise_for_status()

    token = response.json().get("access_token")
    logger.debug(f"Successfully obtained access token (length: {len(token) if token else 0})")
    return token


def get_release_key(access_token):
    """Step 2: Get Release Key by process name from Orchestrator."""
    base_url = UIPATH_CONFIG["orchestrator_url"].rstrip("/")
    process_name = UIPATH_CONFIG["process_name"]

    # Filter by Name (not ProcessKey)
    releases_url = f"{base_url}/odata/Releases?$filter=Name eq '{process_name}'"

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
        "X-UIPATH-OrganizationUnitId": str(UIPATH_CONFIG["folder_id"])
    }

    logger.debug(f"Step 2: Getting release key from: {releases_url}")
    response = requests.get(releases_url, headers=headers)
    logger.debug(f"Releases response status: {response.status_code}")

    if response.status_code != 200:
        logger.error(f"Releases request failed: {response.text}")
        response.raise_for_status()

    data = response.json()
    releases = data.get("value", [])

    if not releases:
        raise ValueError(f"No release found for process: {process_name}")

    release_key = releases[0].get("Key")
    logger.debug(f"Found release key: {release_key}")
    return release_key


def start_uipath_job(client_name):
    """Step 3: Start a UiPath Orchestrator job with the selected client name."""
    if not all([UIPATH_CONFIG["orchestrator_url"], UIPATH_CONFIG["client_id"],
                UIPATH_CONFIG["client_secret"], UIPATH_CONFIG["process_name"]]):
        raise ValueError("UiPath configuration is incomplete. Please configure the .env file.")

    # Step 1: Get access token
    access_token = get_uipath_access_token()

    # Step 2: Get release key dynamically
    release_key = get_release_key(access_token)

    # Step 3: Start job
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

    logger.debug(f"Step 3: Starting job at: {jobs_url}")
    logger.debug(f"Payload: {payload}")

    response = requests.post(jobs_url, json=payload, headers=headers)

    if response.status_code != 200 and response.status_code != 201:
        error_detail = response.text
        logger.error(f"Job start failed: {error_detail}")
        raise Exception(f"Job start failed ({response.status_code}): {error_detail}")

    return response.json()


@app.route("/")
def index():
    """Render main page."""
    return render_template("index.html")


@app.route("/api/clients")
def api_get_clients():
    """API endpoint to get active clients."""
    try:
        clients = get_active_clients()
        return jsonify({"success": True, "clients": clients})
    except FileNotFoundError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/start-job", methods=["POST"])
def api_start_job():
    """API endpoint to start UiPath job."""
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

    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except requests.exceptions.RequestException as e:
        return jsonify({"success": False, "error": f"UiPath API error: {str(e)}"}), 500
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5000)
