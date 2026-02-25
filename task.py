from crewai import Task
from agents import financial_analyst, verifier, investment_advisor, risk_assessor
from tools import read_financial_document


# SILENT BUG F: Tasks 3 and 4 only had context=[analyze_financial_document]
# but NOT context=[verification]. This means investment_advisor and risk_assessor
# never received the document verification result — they had no idea if the
# document was even valid before doing their work. Fixed by including both.

# ── TASK 1: Document Verification ─────────────────────────────────────────────
verification = Task(
    description=(
        "Use the financial_document_reader tool to read the document at: {file_path}\n"
        "Then verify whether it is a legitimate financial document by checking for:\n"
        "  1. Issuing company name and ticker symbol (if applicable)\n"
        "  2. Reporting period (quarter/year)\n"
        "  3. Document type (earnings release, 10-K, 10-Q, annual report, investor deck, etc.)\n"
        "  4. Presence of key sections: income statement, balance sheet, cash flow, or KPIs\n\n"
        "If the document is NOT a financial report, state this clearly and describe what it is.\n"
        "Do not fabricate information. Only report what is present in the document."
    ),
    expected_output=(
        "A structured verification summary:\n"
        "- Document Type: [type]\n"
        "- Issuing Entity: [company name]\n"
        "- Reporting Period: [period]\n"
        "- Key Sections Found: [list]\n"
        "- Verification Status: VALID FINANCIAL DOCUMENT or NOT A FINANCIAL DOCUMENT\n"
        "- Brief reasoning (2-3 sentences) based only on document content"
    ),
    agent=verifier,
    tools=[read_financial_document],
    async_execution=False,
)

# ── TASK 2: Core Financial Analysis ───────────────────────────────────────────
analyze_financial_document = Task(
    description=(
        "Using the verified financial document at {file_path}, perform a comprehensive "
        "analysis addressing: {query}\n\n"
        "You MUST call the financial_document_reader tool with path={file_path} first.\n"
        "Then analyze the content covering (where data is available):\n"
        "  1. Revenue and earnings performance (YoY / QoQ trends)\n"
        "  2. Profitability metrics (gross margin, operating margin, net margin)\n"
        "  3. Balance sheet health (assets, liabilities, equity, debt levels)\n"
        "  4. Cash flow position (operating, investing, financing)\n"
        "  5. Key performance indicators specific to this company/sector\n"
        "  6. Management guidance or forward-looking statements (if present)\n\n"
        "Base ALL findings strictly on the document content. "
        "Label any inference as 'Analyst Note:' to distinguish from documented facts. "
        "Do NOT include URLs unless they appear verbatim in the document."
    ),
    expected_output=(
        "A structured financial analysis report:\n"
        "1. Executive Summary (3-5 sentences answering the user's query)\n"
        "2. Financial Performance (key metrics with actual figures)\n"
        "3. Balance Sheet Overview\n"
        "4. Cash Flow Summary\n"
        "5. Key Highlights & Notable Items\n"
        "6. Analyst Notes (clearly labeled inferences, if any)\n\n"
        "Use specific numbers from the document. No fabricated data. No invented URLs."
    ),
    agent=financial_analyst,
    tools=[read_financial_document],
    context=[verification],
    async_execution=False,
)

# ── TASK 3: Investment Analysis ────────────────────────────────────────────────
investment_analysis = Task(
    description=(
        "Based on the financial analysis completed for the document at {file_path}, "
        "provide an objective investment perspective relevant to: {query}\n\n"
        "Structure your response as a SWOT analysis:\n"
        "  - Strengths: positive financial indicators visible in the document\n"
        "  - Weaknesses: concerning metrics, declining trends, or vulnerabilities\n"
        "  - Opportunities: growth drivers, market tailwinds, or expansion signals\n"
        "  - Threats: risk factors, competitive pressures, or macro concerns\n\n"
        "Do NOT recommend specific buy/sell actions or financial products. "
        "Do NOT fabricate market data. Always include this disclaimer:\n"
        "'This analysis is for informational purposes only and does not constitute "
        "personalized financial advice.'"
    ),
    expected_output=(
        "A structured investment perspective report:\n"
        "1. SWOT Analysis — each point backed by a specific figure from the document\n"
        "2. Key Investor Considerations (3-5 bullet points)\n"
        "3. Disclaimer: 'This analysis is for informational purposes only...'\n\n"
        "No fabricated data, no invented product recommendations, no fake URLs."
    ),
    agent=investment_advisor,
    tools=[read_financial_document],
    context=[verification, analyze_financial_document],  # SILENT BUG F FIX
    async_execution=False,
)

# ── TASK 4: Risk Assessment ────────────────────────────────────────────────────
risk_assessment = Task(
    description=(
        "Using the financial document at {file_path} and the analyses completed so far, "
        "produce a structured risk assessment addressing: {query}\n\n"
        "Evaluate these risk categories based on evidence in the document:\n"
        "  1. Market Risk — exposure to market price changes, interest rates, FX\n"
        "  2. Liquidity Risk — ability to meet short-term obligations\n"
        "  3. Credit Risk — debt levels, covenants, counterparty exposure\n"
        "  4. Operational Risk — operational challenges or one-time charges\n"
        "  5. Regulatory/Compliance Risk — legal proceedings or regulatory mentions\n\n"
        "For each category: cite supporting evidence, assign a risk level "
        "(Low / Moderate / High / Not Determinable), and explain your reasoning.\n\n"
        "Do not fabricate risk scenarios not supported by the document."
    ),
    expected_output=(
        "A structured risk assessment report:\n"
        "1. Risk Summary Table:\n"
        "   | Risk Category | Risk Level | Key Evidence | Notes |\n"
        "2. Detailed Risk Analysis (one paragraph per category)\n"
        "3. Overall Risk Profile: [Low / Moderate / High / Mixed] with justification\n"
        "4. Risk Mitigants identified in the document (if any)\n\n"
        "All risk ratings must be justified by specific document content."
    ),
    agent=risk_assessor,
    tools=[read_financial_document],
    context=[verification, analyze_financial_document],  # SILENT BUG F FIX
    async_execution=False,
)
