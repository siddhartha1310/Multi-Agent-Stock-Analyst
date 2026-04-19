from typing import Callable, Any, Dict
from loguru import logger
from src.stock_analysis.state import AgentState

def create_agent_node(name: str, expert_logic: Callable[[AgentState], Any]) -> Callable[[AgentState], AgentState]:
    """
    A factory function that wraps expert logic into a standard LangGraph node.
    Handles logging and error catching for all agents.
    """
    def agent_node(state: AgentState) -> Dict[str, Any]:
        logger.info(f"--- STARTING AGENT: {name} [{state['symbol']}] ---")
        
        try:
            # Execute the specific agent logic
            updates = expert_logic(state)
            
            logger.success(f"--- COMPLETED AGENT: {name} ---")
            return updates or {}
            
        except Exception as e:
            error_msg = f"Agent {name} failed: {str(e)}"
            logger.error(error_msg)
            return {"errors": [error_msg]}
            
    return agent_node
