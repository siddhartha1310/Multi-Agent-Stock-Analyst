import yaml
import os
from loguru import logger
from typing import List, Dict, Any

def get_stock_list(source: str = "config", manual_symbol: str = None) -> List[str]:
    """
    Retrieves the list of stock symbols to process.
    Sources: 'config' (stocks.yaml), 'nifty50' (static/scraped), or 'manual' (CLI symbol).
    """
    if manual_symbol:
        logger.info(f"Source: Manual Symbol -> {manual_symbol}")
        return [manual_symbol]

    if source == "nifty50":
        logger.info("Source: Nifty 50 Index")
        # Static list for now, could be dynamic in future
        return [
            "RELIANCE", "TCS", "HDFCBANK", "ICICIBANK", "BHARTIARTL", 
            "INFY", "ITC", "SBIN", "LICI", "HINDUNILVR"
        ]

    # Default: Read from stocks.yaml
    config_path = "stocks.yaml"
    if not os.path.exists(config_path):
        logger.warning(f"{config_path} not found. Returning empty list.")
        return []

    try:
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
            custom_stocks = config.get("universe", {}).get("custom", [])
            logger.info(f"Source: stocks.yaml -> Found {len(custom_stocks)} stocks.")
            return custom_stocks
    except Exception as e:
        logger.error(f"Error reading stocks.yaml: {e}")
        return []
