from typing import TypedDict, List, Dict, Any, Optional, Annotated
import operator

class AgentState(TypedDict):
    """
    The shared memory state for the stock analysis multi-agent system.
    """
    symbol: str
    exchange: str                           # e.g., 'NSE', 'NASDAQ', 'NYSE'
    raw_data: Optional[Dict[str, Any]]          # From Agent 1 (Scraping)
    valuation_data: Optional[Dict[str, Any]]    # From Agent 2 (iValue)
    quality_data: Optional[Dict[str, Any]]      # From Agent 3 (Deep Dive)
    final_scores: Optional[Dict[str, Any]]      # From Agent 4 (Watchlist)
    errors: Annotated[List[str], operator.add]  # Reducer to collect errors from parallel branches
