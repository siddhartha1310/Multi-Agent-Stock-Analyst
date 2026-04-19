# ---------------------------------------------------------------------------
# SPEC:    docs/stock-analysis/spec/01-connectivity.md
# SLICE:   01 — Connectivity & Integration Baseline
# LAYER:   INTERNAL
# ACs:     AC-1, AC-2, AC-3, AC-4
# DEPS:    00-environment CONTRACT
# ---------------------------------------------------------------------------

import os
from loguru import logger
from dotenv import load_dotenv
from google.oauth2 import service_account
from googleapiclient.discovery import build
from src.stock_analysis.llm import ChatOpenRouter

# [SPEC: 01-connectivity.md | AC-1, AC-2 | CONTRACT]
def verify_openrouter_connectivity(model: str) -> bool:
    """Sends a ping prompt to OpenRouter and returns success."""
    load_dotenv(override=True)
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        logger.error("OPENROUTER_API_KEY not found in .env")
        return False
    
    try:
        llm = ChatOpenRouter(
            openai_api_key=api_key,
            model=model
        )
        response = llm.invoke("Ping")
        logger.info(f"OpenRouter ({model}) response: {response.content.strip()}")
        return len(response.content) > 0
    except Exception as e:
        logger.error(f"OpenRouter ({model}) connectivity failed: {str(e)}")
        return False

# [SPEC: 01-connectivity.md | AC-3, AC-4 | CONTRACT]
def verify_google_sheets_connectivity(spreadsheet_id: str) -> str:
    """Authenticates with Google Sheets and returns the spreadsheet title."""
    load_dotenv(override=True)
    creds_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS")
    
    if not creds_path:
        raise ValueError("GOOGLE_SHEETS_CREDENTIALS path not found in .env")
    
    if not os.path.exists(creds_path):
        raise FileNotFoundError(f"Service account file not found at: {creds_path}")

    try:
        scopes = ['https://www.googleapis.com/auth/spreadsheets']
        creds = service_account.Credentials.from_service_account_file(creds_path, scopes=scopes)
        service = build('sheets', 'v4', credentials=creds)
        
        spreadsheet = service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
        title = spreadsheet.get('properties', {}).get('title')
        logger.success(f"Successfully connected to Google Sheet: {title}")
        return title
    except Exception as e:
        logger.error(f"Google Sheets connectivity failed: {str(e)}")
        raise

def validate_environment() -> bool:
    """Checks if all required environment variables are present."""
    load_dotenv(override=True)
    required = ["OPENROUTER_API_KEY", "GOOGLE_SHEETS_CREDENTIALS", "SPREADSHEET_ID"]
    missing = [var for var in required if not os.getenv(var)]
    
    if missing:
        logger.error(f"Missing environment variables: {', '.join(missing)}")
        return False
    
    logger.success("Environment variables validated.")
    return True
