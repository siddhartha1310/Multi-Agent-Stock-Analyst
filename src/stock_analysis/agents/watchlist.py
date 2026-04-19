import os
import datetime
from loguru import logger
from typing import Dict, Any, List
from google.oauth2 import service_account
from googleapiclient.discovery import build
from dotenv import load_dotenv

from src.stock_analysis.state import AgentState
from src.stock_analysis.nodes.base import create_agent_node

def _watchlist_expert_logic(state: AgentState) -> Dict[str, Any]:
    """
    Internal expert logic for Agent 4 (Watchlist Persistence).
    Strictly Append-Only with live Google Sheets formulas.
    """
    symbol = state["symbol"]
    
    load_dotenv(override=True)
    creds_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS")
    spreadsheet_id = os.getenv("SPREADSHEET_ID")
    
    if not creds_path or not spreadsheet_id:
        raise ValueError("Missing Google Sheets configuration in .env")

    try:
        scopes = ['https://www.googleapis.com/auth/spreadsheets']
        creds = service_account.Credentials.from_service_account_file(creds_path, scopes=scopes)
        service = build('sheets', 'v4', credentials=creds)
        
        exchange = state.get("exchange", "NSE")
        
        # 1. Fetch current sheet to determine the next row number
        sheet_data = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range="watchlist!A:A"
        ).execute()
        next_row = len(sheet_data.get('values', [])) + 1
        
        # 2. Define Formulas for live updates using dynamic exchange
        # Note: We use string literals for formulas to ensure Google parses them
        n = next_row
        score_f = f"=(E{n}*0.5)+(IF(J{n}<0.12,0,MIN(10,J{n}*50))*0.5)"
        mcap_f = f'=IFERROR(GOOGLEFINANCE("{exchange}:"&C{n}, "marketcap"), "N/A")'
        qscore_f = f"=(0.4*F{n})+(0.6*G{n})"
        price_f = f'=IFERROR(GOOGLEFINANCE("{exchange}:"&C{n}, "price"), "N/A")'
        cagr_f = f"=IFERROR(((I{n}*(1.12^5))/H{n})^(1/5)-1, 0)"

        # 3. Prepare Row Data
        row_data = [
            datetime.datetime.now().strftime("%Y-%m-%d"),
            score_f,
            symbol,
            mcap_f,
            qscore_f,
            state["quality_data"].get("q_owner", 0),
            state["quality_data"].get("q_moat", 0),
            price_f,
            state["valuation_data"].get("weighted_iv", 0),
            cagr_f
        ]
        
        # --- APPEND-ONLY WRITE ---
        body = {'values': [row_data]}
        result = service.spreadsheets().values().append(
            spreadsheetId=spreadsheet_id,
            range="watchlist!A:J",
            valueInputOption="USER_ENTERED",
            insertDataOption="INSERT_ROWS",
            body=body
        ).execute()
        
        logger.success(f"Appended new row for {symbol} ({exchange}) to Google Sheet with formulas.")
        
        return {
            "final_scores": {"row": next_row, "formula_based": True},
            "sheets_result": result
        }
    except Exception as e:
        logger.error(f"Google Sheets append failed: {e}")
        raise e

# The Public Node
update_watchlist_node = create_agent_node("WatchlistUpdate", _watchlist_expert_logic)
