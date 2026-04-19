import os
import re
import time
from loguru import logger
from typing import Dict, Any, List, Optional, Tuple

from src.stock_analysis.state import AgentState
from src.stock_analysis.nodes.base import create_agent_node
from src.stock_analysis.llm import get_model

def _extract_quality_scores(text: str, symbol: str) -> Tuple[float, float]:
    """
    Extracts MOAT Score and Management Quality Score from LLM markdown.
    Uses multiple patterns and an LLM fallback if necessary.
    """
    if not text:
        return 0.0, 0.0

    def find_num(pattern, string):
        match = re.search(pattern, string, re.IGNORECASE)
        return float(match.group(1)) if match else None

    # 1. Try Multiple Regex Patterns
    moat_patterns = [
        r"MOAT Score \(1-10\):\s*(\d+\.?\d*)",
        r"MOAT Score:\s*(\d+\.?\d*)",
        r"\*\*MOAT Score\*\*:\s*(\d+\.?\d*)",
        r"Moat:\s*(\d+\.?\d*)\/10"
    ]
    
    mgmt_patterns = [
        r"Management Quality Score:\s*(\d+\.?\d*)",
        r"Management Quality Score:\s*(\d+\.?\d*)\s*\/",
        r"\*\*Management Quality Score\*\*:\s*(\d+\.?\d*)",
        r"Management Score:\s*(\d+\.?\d*)"
    ]

    moat_score = None
    for p in moat_patterns:
        moat_score = find_num(p, text)
        if moat_score is not None: break

    mgmt_score = None
    for p in mgmt_patterns:
        mgmt_score = find_num(p, text)
        if mgmt_score is not None: break

    # 2. LLM FALLBACK: If regex fails but we have a report, ask LLM to find the number
    if (moat_score is None or mgmt_score is None) and len(text) > 100:
        logger.info(f"Regex extraction incomplete for {symbol}. Invoking LLM Smart Extractor...")
        try:
            llm = get_model("default")
            # Pass a snippet of the report to the LLM to extract scores
            extraction_prompt = f"Analyze the following stock report for {symbol} and extract the MOAT Score (1-10) and Management Quality Score (1-10). Return only as: MOAT:X, MGMT:Y\n\nReport Snippet:\n{text[:4000]}"
            res = llm.invoke(extraction_prompt)
            
            if moat_score is None:
                m_match = re.search(r"MOAT:?\s*(\d+\.?\d*)", res.content, re.IGNORECASE)
                if m_match: moat_score = float(m_match.group(1))
            
            if mgmt_score is None:
                g_match = re.search(r"MGMT:?\s*(\d+\.?\d*)", res.content, re.IGNORECASE)
                if g_match: mgmt_score = float(g_match.group(1))
                
            logger.success(f"LLM Smart Extractor recovered scores for {symbol}: Moat={moat_score}, Mgmt={mgmt_score}")
        except Exception as e:
            logger.warning(f"LLM Smart Extractor failed: {e}")

    return moat_score or 0.0, mgmt_score or 0.0

def _run_single_quality_analysis(symbol: str, agent_type: str, prompt: str) -> Tuple[str, float, float]:
    """Runs quality analysis for a single model and extracts results."""
    logger.info(f"Invoking {agent_type} for quality analysis on {symbol}...")
    try:
        llm = get_model(agent_type)
        response = llm.invoke(prompt)
        report = response.content
        
        q_moat, q_owner = _extract_quality_scores(report, symbol)
        return report, q_moat, q_owner
    except Exception as e:
        logger.error(f"Quality analysis for {agent_type} failed: {e}")
        return "", 0.0, 0.0

def _quality_expert_logic(state: AgentState) -> Dict[str, Any]:
    """
    Internal expert logic for Agent 3 (Redundant Quality Analysis).
    Ensures scores are populated via Smart Extraction.
    """
    symbol = state["symbol"]
    prompt_path = "docs/stock-analysis/prompts/agent-3-quality-analysis.md"
    
    with open(prompt_path, "r", encoding="utf-8") as f:
        prompt_template = f.read()
        
    full_prompt = prompt_template.replace("[ ]", symbol, 1)

    # --- DUAL MODEL EXECUTION (Sequential to avoid rate limits) ---
    report_a, moat_a, owner_a = _run_single_quality_analysis(symbol, "quality_a", full_prompt)
    time.sleep(2)
    report_b, moat_b, owner_b = _run_single_quality_analysis(symbol, "quality_b", full_prompt)

    # --- PERSISTENCE ---
    os.makedirs("data/quality", exist_ok=True)
    paths = []
    if report_a:
        path_a = f"data/quality/{symbol}_quality_A.md"
        with open(path_a, "w", encoding="utf-8") as f: f.write(report_a)
        paths.append(path_a)
    if report_b:
        path_b = f"data/quality/{symbol}_quality_B.md"
        with open(path_b, "w", encoding="utf-8") as f: f.write(report_b)
        paths.append(path_b)

    # --- ROBUST AVERAGING (Ignore 0s unless both are 0) ---
    def get_average(a, b):
        vals = [v for v in [a, b] if v > 0]
        return sum(vals) / len(vals) if vals else 0.0

    final_moat = get_average(moat_a, moat_b)
    final_owner = get_average(owner_a, owner_b)

    logger.success(f"Quality analysis complete for {symbol}. Moat Avg: {final_moat} | Owner Avg: {final_owner}")

    return {
        "quality_data": {
            "q_moat": final_moat,
            "q_owner": final_owner,
            "agent_a_report": report_a,
            "agent_b_report": report_b,
            "file_paths": paths
        }
    }

analyze_quality_node = create_agent_node("QualityAnalysis", _quality_expert_logic)
