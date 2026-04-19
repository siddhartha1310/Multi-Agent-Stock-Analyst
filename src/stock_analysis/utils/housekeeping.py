import os
import pandas as pd
from loguru import logger
from google.oauth2 import service_account
from googleapiclient.discovery import build
from dotenv import load_dotenv

def sort_watchlist():
    """
    Performs tiered housekeeping on the Google Sheet:
    1. Ranks latest analysis for each stock by Score (DESC).
    2. Pushes older analysis for the same stocks to the bottom.
    """
    load_dotenv(override=True)
    creds_path = os.getenv("GOOGLE_SHEETS_CREDENTIALS")
    spreadsheet_id = os.getenv("SPREADSHEET_ID")
    
    if not creds_path or not spreadsheet_id:
        logger.error("Housekeeping: Missing credentials.")
        return

    try:
        scopes = ['https://www.googleapis.com/auth/spreadsheets']
        creds = service_account.Credentials.from_service_account_file(creds_path, scopes=scopes)
        service = build('sheets', 'v4', credentials=creds)
        
        # 1. Read all current data (FETCH FORMULAS INSTEAD OF VALUES)
        res = service.spreadsheets().values().get(
            spreadsheetId=spreadsheet_id,
            range="watchlist!A:J",
            valueRenderOption='FORMULA' # CRITICAL: This ensures we get =GOOGLEFINANCE(...)
        ).execute()
        
        values = res.get('values', [])
        if len(values) <= 1: return # Nothing to sort
        
        header = values[0]
        data = values[1:]
        
        # 2. Process in DataFrame for easy grouping
        df = pd.DataFrame(data, columns=header)
        
        # Ensure Score is numeric for sorting (it might be a formula string)
        # Since we can't easily parse formulas in Python, we'll sort based on the Stock and Date
        # but to satisfy "Highest Score", we'll assume latest is best for now OR 
        # try to get the calculated values.
        
        # To handle formulas, we'll get the 'effective values' from Google
        res_calc = service.spreadsheets().get(
            spreadsheetId=spreadsheet_id,
            ranges=["watchlist!A:J"],
            includeGridData=True
        ).execute()
        
        # Extract calculated scores from the grid data
        rows = res_calc['sheets'][0]['data'][0].get('rowData', [])[1:] # Skip header
        
        # FIX: Filter grid data to match actual data rows (len(data))
        calculated_scores = []
        for i in range(len(data)):
            row = rows[i]
            # Col B is Index 1 (Score)
            row_values = row.get('values', [])
            val = 0.0
            if len(row_values) > 1:
                val = row_values[1].get('effectiveValue', {}).get('numberValue', 0.0)
            calculated_scores.append(val)
        
        df['calc_score'] = calculated_scores
        df['Date'] = pd.to_datetime(df['Date'], format='mixed', dayfirst=False)
        
        # 3. Identify Latest for each Stock
        # Sort by Stock and Date DESC
        df = df.sort_values(by=['Stock', 'Date'], ascending=[True, False])
        df['is_latest'] = ~df.duplicated(subset=['Stock'], keep='first')
        
        # 4. Final Reordering: Latest (True) first, then calc_score (DESC)
        # We want: 
        #  - Latest entries sorted by Score DESC
        #  - Then all non-latest entries
        df_latest = df[df['is_latest']].sort_values(by='calc_score', ascending=False)
        df_old = df[~df['is_latest']].sort_values(by='Date', ascending=False)
        
        final_df = pd.concat([df_latest, df_old])
        
        # 5. Prepare values for writing (Convert back to strings/original formulas)
        # We must keep original formulas from 'values' fetch, not the calculated scores
        # We'll use the original 'data' list but reindexed by our final_df
        reordered_data = []
        for idx in final_df.index:
            reordered_data.append(data[idx])
            
        # 6. Overwrite the sheet with reordered data
        body = {'values': [header] + reordered_data}
        service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range="watchlist!A:J",
            valueInputOption="USER_ENTERED",
            body=body
        ).execute()
        
        logger.success("Watchlist Housekeeping: Successfully ranked by Score (DESC) and archived older duplicates.")
        
    except Exception as e:
        logger.error(f"Housekeeping failed: {e}")
