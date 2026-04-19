from langgraph.graph import StateGraph, END
from src.stock_analysis.state import AgentState
from src.stock_analysis.agents.scraper import scrape_stocks_node
from src.stock_analysis.agents.valuation import calculate_intrinsic_value_node
from src.stock_analysis.agents.quality import analyze_quality_node
from src.stock_analysis.agents.watchlist import update_watchlist_node

def build_graph():
    """
    Constructs the multi-agent orchestration graph.
    Flow: Scraper -> [Valuation || Quality] -> Watchlist -> END
    """
    workflow = StateGraph(AgentState)

    # 1. Define Nodes
    workflow.add_node("scraper", scrape_stocks_node)
    workflow.add_node("valuation", calculate_intrinsic_value_node)
    workflow.add_node("quality", analyze_quality_node)
    workflow.add_node("watchlist", update_watchlist_node)

    # 2. Define Edges (Orchestration)
    workflow.set_entry_point("scraper")
    
    # Parallel branch: from scraper to both valuation and quality
    workflow.add_edge("scraper", "valuation")
    workflow.add_edge("scraper", "quality")
    
    # Merge branch: both must finish before reaching the watchlist
    workflow.add_edge("valuation", "watchlist")
    workflow.add_edge("quality", "watchlist")
    
    workflow.add_edge("watchlist", END)

    return workflow.compile()
