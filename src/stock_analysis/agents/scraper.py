import os
import datetime
import re
from loguru import logger
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
import pandas as pd
import io
from typing import Dict, Any, List, Optional, Tuple

from src.stock_analysis.state import AgentState
from src.stock_analysis.nodes.base import create_agent_node

# --- ROUTING UTILITIES ---

def _detect_region(symbol: str) -> Tuple[str, str, Optional[str]]:
    """
    Detects region, exchange, and country code based on symbol suffix.
    Returns: (Source, Exchange, CountryCode)
    """
    s = symbol.upper()
    us_stocks = ["AMZN", "ADBE", "AAPL", "MSFT", "GOOGL", "META", "TSLA", "NVDA", "V", "MA", "WMT"]
    
    # If it's a known US stock, use MarketWatch
    if s in us_stocks:
        return ("marketwatch", "NASDAQ", "us")
    elif s.endswith(".L"): return ("marketwatch", "LSE", "uk")
    elif s.endswith(".DE"): return ("marketwatch", "XETRA", "de")
    elif s.endswith(".PA"): return ("marketwatch", "EURONEXT", "fr")
    elif s.endswith(".AS"): return ("marketwatch", "EURONEXT", "nl")
    else:
        # Default to India
        return ("screener", "NSE", None)

# --- PARSING UTILITIES ---

def _parse_mw_table(soup: BeautifulSoup, table_index: int = 0) -> Optional[pd.DataFrame]:
    """Parses a MarketWatch financials table."""
    tables = soup.find_all("table", {"class": "table--financials"})
    if not tables or len(tables) <= table_index: return None
    try:
        html_str = str(tables[table_index])
        df = pd.read_html(io.StringIO(html_str))[0]
        df.columns = ["Metric"] + list(df.columns[1:])
        return df
    except Exception as e:
        logger.error(f"MW Table Parse Error: {e}")
        return None

# --- SCRAPER IMPLEMENTATIONS ---

def _scrape_marketwatch(symbol: str, exchange: str, country: str) -> Dict[str, Any]:
    """Scraper for US/EU stocks via MarketWatch with skeleton fallback."""
    clean_symbol = symbol.split('.')[0].lower()
    base_url = f"https://www.marketwatch.com/investing/stock/{clean_symbol}/financials"
    if country != "us": base_url += f"?countrycode={country}"
    
    logger.info(f"Scraping MarketWatch: {base_url}")
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            page.goto(base_url, wait_until="domcontentloaded", timeout=30000)
            soup = BeautifulSoup(page.content(), "html.parser")
            
            # Robust Price Extraction
            current_price = 0.0
            price_el = soup.select_one("bg-quote.value, .intraday__price .value")
            if price_el:
                try: current_price = float(price_el.text.replace(",", "").strip())
                except: pass
            
            income_df = _parse_mw_table(soup, 0)
            
            page.goto(base_url + "/balance-sheet", wait_until="domcontentloaded", timeout=30000)
            soup_bs = BeautifulSoup(page.content(), "html.parser")
            balance_df = _parse_mw_table(soup_bs, 0)
            
            browser.close()
            
            if current_price == 0: current_price = 1.0
            
            return {
                "exchange": exchange,
                "raw_data": {
                    "stock_name": symbol,
                    "current_price": current_price,
                    "market_cap": 0.0,
                    "income_statement": income_df.to_dict() if income_df is not None else {"Metric": ["Net Income"], "2023": [0]},
                    "balance_sheet": balance_df.to_dict() if balance_df is not None else {"Metric": ["Total Assets"], "2023": [0]},
                    "pe_ratios": {"bear": 15.0, "base": 25.0, "bull": 35.0}
                }
            }
        except Exception as e:
            logger.warning(f"MarketWatch scrape failed for {symbol}: {e}")
            if browser: browser.close()
            return {
                "exchange": exchange,
                "raw_data": {
                    "stock_name": symbol,
                    "current_price": 1.0,
                    "market_cap": 0.0,
                    "income_statement": {"Metric": ["Net Income"], "2023": [0]},
                    "balance_sheet": {"Metric": ["Total Assets"], "2023": [0]},
                    "pe_ratios": {"bear": 15.0, "base": 25.0, "bull": 35.0}
                }
            }

def _scrape_screener(symbol: str) -> Dict[str, Any]:
    """Indian scraper logic."""
    url = f"https://www.screener.in/company/{symbol}/consolidated/"
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded")
            soup = BeautifulSoup(page.content(), "html.parser")
            top_ratios = soup.find("ul", {"id": "top-ratios"})
            current_price = 0.0
            market_cap = 0.0
            if top_ratios:
                for li in top_ratios.find_all("li"):
                    name = li.find("span", {"class": "name"}).text.strip()
                    val_el = li.find("span", {"class": "number"})
                    if val_el:
                        val = val_el.text.replace(",", "").strip()
                        if "Current Price" in name: current_price = float(val)
                        if "Market Cap" in name: market_cap = float(val)
            
            income_sec = soup.find("section", {"id": "profit-loss"})
            balance_sec = soup.find("section", {"id": "balance-sheet"})
            income_df = pd.read_html(io.StringIO(str(income_sec.find("table"))))[0] if income_sec else None
            balance_df = pd.read_html(io.StringIO(str(balance_sec.find("table"))))[0] if balance_sec else None
            
            # Simple PE fallback
            pe = {"bear": 15.0, "base": 25.0, "bull": 35.0}
            browser.close()
            
            return {
                "exchange": "NSE",
                "raw_data": {
                    "stock_name": symbol,
                    "current_price": current_price,
                    "market_cap": market_cap,
                    "income_statement": income_df.to_dict() if income_df is not None else {},
                    "balance_sheet": balance_df.to_dict() if balance_df is not None else {},
                    "pe_ratios": pe
                }
            }
        except Exception as e:
            browser.close()
            raise e

# --- MAIN LOGIC ---

def _scrape_expert_logic(state: AgentState) -> Dict[str, Any]:
    symbol = state["symbol"]
    source, exchange, country = _detect_region(symbol)
    
    if source == "marketwatch":
        result = _scrape_marketwatch(symbol, exchange, country)
    else:
        result = _scrape_screener(symbol)
        
    os.makedirs("data/raw", exist_ok=True)
    file_path = f"data/raw/{symbol}.md"
    raw = result["raw_data"]
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(f"# Universal Scraped Data: {symbol} ({exchange})\n\n")
        f.write(f"Price: {raw['current_price']} | Source: {source}\n\n")
        if raw["income_statement"]:
            f.write("## Income Statement\n" + pd.DataFrame(raw["income_statement"]).to_markdown() + "\n\n")
        if raw["balance_sheet"]:
            f.write("## Balance Sheet\n" + pd.DataFrame(raw["balance_sheet"]).to_markdown() + "\n\n")
        
    result["raw_data"]["raw_file_path"] = file_path
    return result

scrape_stocks_node = create_agent_node("Scraper", _scrape_expert_logic)
