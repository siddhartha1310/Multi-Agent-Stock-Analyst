import os
import argparse
from loguru import logger
from dotenv import load_dotenv

from src.stock_analysis.graph import build_graph
from src.stock_analysis.utils.inputs import get_stock_list
from src.stock_analysis.utils.housekeeping import sort_watchlist

def main():
    parser = argparse.ArgumentParser(description="Multi-Agent Stock Analyst CLI")
    parser.add_argument("--source", type=str, default="config", choices=["config", "nifty50"], help="Input source")
    parser.add_argument("--symbol", type=str, help="Manually specify a single stock symbol")
    args = parser.parse_args()

    load_dotenv(override=True)
    
    # 1. Get stock list
    stocks = get_stock_list(source=args.source, manual_symbol=args.symbol)
    if not stocks:
        logger.error("No stocks found to process. Exiting.")
        return

    logger.info(f"--- STARTING BATCH PROCESSING ({len(stocks)} stocks) ---")
    
    # 2. Build the graph
    app = build_graph()
    
    # 3. Process each stock
    for symbol in stocks:
        logger.info(f"Processing Stock: {symbol}")
        
        initial_state = {
            "symbol": symbol,
            "exchange": "NSE", # Default, Scraper will update
            "raw_data": None,
            "valuation_data": None,
            "quality_data": None,
            "final_scores": None,
            "errors": []
        }
        
        try:
            # Run orchestration
            app.invoke(initial_state)
            logger.success(f"Successfully processed {symbol}.")
        except Exception as e:
            logger.error(f"Failed to process {symbol}: {e}")

    # 4. Housekeeping (Final Sorting)
    logger.info("Starting final housekeeping (sorting)...")
    sort_watchlist()
    
    logger.success("--- BATCH COMPLETE ---")

if __name__ == "__main__":
    main()
