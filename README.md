# Multi-Agent Stock Analyst

An automated stock analysis system powered by **LangGraph**, designed to perform deep fundamental research, intrinsic value calculation, and quality scoring. This tool orchestrates multiple specialized agents to transform raw stock symbols into actionable investment insights.

## 🚀 Overview

This project uses a multi-agent orchestration pattern to simulate the workflow of a professional equity research desk. It handles everything from data collection and financial modeling to final portfolio scoring.

### The Agent Workflow
1.  **Scraper Agent**: Extracts real-time financial data, P/E ranges, and chart information from sources like Screener.in using Playwright.
2.  **Valuation Agent (iValue)**: Performs intrinsic value calculations using DCF-style modeling across Bear, Base, and Bull scenarios.
3.  **Quality Agent (Deep Dive)**: Analyzes business moats, owner quality, and qualitative risks.
4.  **Watchlist Agent**: Aggregates all data into a final "Priority Score" and synchronizes the results with a Google Sheets dashboard.

## 🏗️ Architecture

The system is built on **LangGraph**, enabling a non-linear workflow where Valuation and Quality analysis happen in parallel to maximize efficiency.

```mermaid
graph TD
    Start((Start)) --> Scraper[Scraper Agent]
    Scraper --> Valuation[Valuation Agent]
    Scraper --> Quality[Quality Agent]
    Valuation --> Watchlist[Watchlist Agent]
    Quality --> Watchlist
    Watchlist --> End((End))
```

## 🛠️ Features

- **Parallel Execution**: Quality and Valuation agents run concurrently.
- **Intrinsic Value Modeling**: Weighted valuation across multiple market scenarios.
- **Automated Reporting**: Generates Markdown reports for every stock analyzed.
- **Google Sheets Integration**: Real-time updates to your personal investment watchlist.
- **Error Resilience**: Integrated error-handling via LangGraph reducers to prevent pipeline failures.

## 📦 Setup & Installation

### Prerequisites
- Python 3.12+
- `uv` (recommended package manager)
- Playwright browsers

### 1. Clone & Install
```bash
git clone https://github.com/siddhartha1310/Multi-Agent-Stock-Analyst
cd Multi-Agent-Stock-Analyst
uv sync
uv run playwright install chromium
```

### 2. Configuration
Create a `.env` file in the root directory:
```env
OPENROUTER_API_KEY=your_key_here
GOOGLE_SHEET_ID=your_sheet_id_here
```

### 3. Google Sheets Setup
Place your `service_account.json` credentials in the `credentials/` folder to enable the Watchlist Agent.

## 🚦 Usage

To analyze stocks listed in your `stocks.yaml`:
```bash
uv run python -m src.stock_analysis.main
```

## 📂 Project Structure

- `src/stock_analysis/agents/`: Logic for individual specialist agents.
- `src/stock_analysis/graph.py`: LangGraph workflow definition.
- `src/stock_analysis/state.py`: Shared memory structure (AgentState).
- `data/`: Local persistence for raw data and analysis reports (excluded from git).

## ⚖️ License
MIT
