import os
import re
from loguru import logger
from typing import Dict, Any, List, Optional
import pandas as pd
import io

from src.stock_analysis.state import AgentState
from src.stock_analysis.nodes.base import create_agent_node
from src.stock_analysis.llm import get_model

def _parse_markdown_tables(text: str) -> List[Dict[str, Any]]:
    """
    Parses all markdown tables from LLM text output into a list of dictionaries.
    More robust implementation for LLM variations.
    """
    tables = []
    lines = text.split('\n')
    current_table = []
    
    for line in lines:
        clean_line = line.strip()
        if clean_line.startswith('|') and clean_line.endswith('|'):
            # This line is part of a table
            cells = [cell.strip() for cell in clean_line.split('|') if cell.strip() != '']
            if cells and all(c == '-' or c.startswith(':') or c.endswith(':') for c in cells[0]) and '-' in cells[0]:
                # Skip the separator line (|---|---|)
                continue
            current_table.append(cells)
        else:
            # Not a table line, process current_table if exists
            if current_table:
                if len(current_table) > 1:
                    headers = current_table[0]
                    rows = current_table[1:]
                    table_data = []
                    for row in rows:
                        # Ensure row has same number of cells as headers
                        if len(row) == len(headers):
                            table_data.append(dict(zip(headers, row)))
                    tables.append(table_data)
                current_table = []
                
    # Handle case where table is at the very end of the text
    if current_table and len(current_table) > 1:
        headers = current_table[0]
        rows = current_table[1:]
        table_data = []
        for row in rows:
            if len(row) == len(headers):
                table_data.append(dict(zip(headers, row)))
        tables.append(table_data)
            
    return tables

def _valuation_expert_logic(state: AgentState) -> Dict[str, Any]:
    """
    Internal expert logic for Agent 2 (Intrinsic Value).
    """
    raw = state.get("raw_data")
    if not raw:
        raise ValueError("Agent 2 requires raw_data from Agent 1.")
        
    symbol = state["symbol"]
    prompt_path = "docs/stock-analysis/prompts/agent-2-intrinsic-value.md"
    
    with open(prompt_path, "r", encoding="utf-8") as f:
        prompt_template = f.read()
        
    # Prepare Data Input String
    income_df = pd.DataFrame(raw["income_statement"])
    balance_df = pd.DataFrame(raw["balance_sheet"])
    pe = raw["pe_ratios"]
    
    data_input = f"""
Income Statement (5–10 years):
{income_df.to_string(index=False)}

Balance Sheet (latest):
{balance_df.to_string(index=False)}

Market Multiples (P/E for Bear, Base, Bull):
Bear: {pe['bear']}
Base: {pe['base']}
Bull: {pe['bull']}

Current Market Price (CMP): {raw['current_price']}
"""
    
    # Format the prompt
    full_prompt = prompt_template.replace("[ ]", data_input, 1) # Injecting into the first placeholder
    # Clean up any other potential placeholders in the template if they exist
    full_prompt = full_prompt.replace("[Value]", "").replace("[Start Year]", "").replace("[End Year]", "")

    logger.info(f"Invoking LLM for valuation analysis on {symbol}...")
    llm = get_model("default")
    try:
        response = llm.invoke(full_prompt)
        if not response or not response.content:
            raise ValueError("LLM returned an empty response.")
        
        logger.debug(f"LLM Response received (first 200 chars): {response.content[:200]}...")
    except Exception as e:
        logger.error(f"LLM invocation failed: {e}")
        raise e
    
    # Parse tables from response
    tables = _parse_markdown_tables(response.content)
    logger.info(f"Extracted {len(tables)} tables from LLM response.")
    
    # Extract key metrics (Weighted IV and Verdict)
    weighted_iv = 0.0
    verdict = "N/A"
    
    if tables:
        try:
            for table in tables:
                if not table: continue
                # Identify the summary table
                first_row = table[0]
                vals_lower = [str(v).lower() for v in first_row.values()]
                keys_lower = [str(k).lower() for k in first_row.keys()]
                
                if any("weighted intrinsic value" in v for v in vals_lower) or \
                   any("weighted intrinsic value" in k for k in keys_lower):
                    for row in table:
                        vals = list(row.values())
                        metric_name = str(vals[0]).lower()
                        if "weighted intrinsic value" in metric_name or "iv" in metric_name:
                            val_str = str(vals[1]).replace(",", "").replace("₹", "").strip()
                            weighted_iv = float(re.findall(r"[-+]?\d*\.\d+|\d+", val_str)[0])
                        if "verdict" in metric_name:
                            verdict = str(vals[1]).upper()
                    break
        except Exception as e:
            logger.error(f"Error extracting metrics from tables: {e}")

    # --- LLM SMART RECOVERY FOR IV (IF 0.0) ---
    if weighted_iv == 0 and len(response.content) > 50:
        logger.info(f"Table extraction failed for {symbol} IV. Invoking LLM Smart Extractor...")
        try:
            # Using the same model but asking for just the number
            extraction_prompt = f"From the following financial analysis report for {symbol}, extract the 'Weighted Intrinsic Value' and the 'Verdict'. Return only as: IV:X, VERDICT:Y\n\nReport:\n{response.content}"
            res = llm.invoke(extraction_prompt)
            iv_match = re.search(r"IV:?\s*(\d+\.?\d*)", res.content, re.IGNORECASE)
            if iv_match: weighted_iv = float(iv_match.group(1))
            v_match = re.search(r"VERDICT:?\s*(\w+)", res.content, re.IGNORECASE)
            if v_match: verdict = v_match.group(1).upper()
            logger.success(f"LLM Smart Extractor recovered IV for {symbol}: {weighted_iv}")
        except Exception as e:
            logger.warning(f"LLM Smart Extractor for IV failed: {e}")

    # --- SAVE TO DATA DIRECTORY ---
    os.makedirs("data/valuation", exist_ok=True)
    report_path = f"data/valuation/{symbol}_valuation.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(response.content)
    
    logger.success(f"Valuation report saved to {report_path}")

    return {
        "valuation_data": {
            "full_report": response.content,
            "tables": tables,
            "weighted_iv": weighted_iv,
            "verdict": verdict,
            "report_file_path": report_path
        }
    }

# The Public Node
calculate_intrinsic_value_node = create_agent_node("Valuation", _valuation_expert_logic)
