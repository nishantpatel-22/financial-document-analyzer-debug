import os
from dotenv import load_dotenv
load_dotenv()

from crewai import Agent, LLM

# SILENT BUG D: If OPENAI_API_KEY is missing, LLM() constructs silently but
# every agent call fails at runtime with a cryptic auth error deep inside litellm.
# Fail fast here at startup with a clear human-readable message.
api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    raise EnvironmentError(
        "\n[STARTUP ERROR] OPENAI_API_KEY is not set.\n"
        "Please create a .env file in the project root and add:\n"
        "  OPENAI_API_KEY=sk-your-key-here\n"
        "Get a key at: https://platform.openai.com/api-keys\n"
    )

llm = LLM(
    model=os.getenv("MODEL", "openai/gpt-4o-mini"),
    api_key=api_key,
)

from tools import read_financial_document, search_tool


# SILENT BUG E: all agents had memory=True but no shared memory store was
# configured. CrewAI defaults to an in-process ChromaDB instance which works,
# but for verifier/investment_advisor/risk_assessor there is no benefit to
# memory since they each run once per job. Leaving memory=True on all of them
# causes unnecessary ChromaDB overhead and can cause cross-job memory bleed
# where one analysis influences the next. Set memory=False on single-use agents.

financial_analyst = Agent(
    role="Senior Financial Analyst",
    goal=(
        "Provide a thorough, evidence-based analysis of the financial document "
        "at {file_path} in response to: {query}. "
        "Extract key financial metrics, identify trends, and deliver structured "
        "insights grounded exclusively in the document content. "
        "Do not speculate beyond what the data supports."
    ),
    verbose=True,
    memory=True,   # analyst benefits from memory across iterations
    backstory=(
        "You are a CFA-certified financial analyst with 15 years of experience "
        "evaluating earnings reports, balance sheets, and 10-K/10-Q filings for "
        "institutional investors. You are methodical, precise, and always cite "
        "specific figures from the documents you review. You never make up data "
        "and always clearly distinguish between documented facts and analytical "
        "inference. You communicate complex financial information in clear, "
        "structured language."
    ),
    tools=[read_financial_document, search_tool],
    llm=llm,
    max_iter=3,
    max_rpm=10,
    allow_delegation=False,
)

verifier = Agent(
    role="Financial Document Verifier",
    goal=(
        "Read the document at {file_path} using the financial_document_reader tool. "
        "Verify whether it is a legitimate financial report (earnings release, "
        "annual report, 10-K, 10-Q, investor presentation). "
        "Confirm the document type, issuing entity, and reporting period. "
        "If it is not a financial report, clearly state this and describe what it is."
    ),
    verbose=True,
    memory=False,  # single-use per job — no memory benefit
    backstory=(
        "You are a financial compliance specialist with experience in document "
        "validation for investment firms. You have reviewed thousands of financial "
        "filings and can quickly identify the structure, format, and key sections "
        "of legitimate financial documents. You are thorough and accurate — you "
        "never approve a document as financial if it clearly is not."
    ),
    tools=[read_financial_document],
    llm=llm,
    max_iter=3,
    max_rpm=10,
    allow_delegation=False,
)

investment_advisor = Agent(
    role="Investment Strategy Advisor",
    goal=(
        "Based on the verified financial document analysis, provide objective "
        "investment considerations relevant to {query}. "
        "Identify strengths, weaknesses, opportunities, and risks (SWOT) "
        "that may be relevant to an investor. Always include appropriate "
        "disclaimers that this is not personalized financial advice."
    ),
    verbose=True,
    memory=False,  # single-use per job — no memory benefit
    backstory=(
        "You are a chartered investment advisor with expertise in equity research "
        "and portfolio strategy. You provide balanced, evidence-based investment "
        "perspectives grounded in company fundamentals. You always disclose that "
        "your output is informational and not a substitute for personalized "
        "financial advice from a licensed advisor. "
        "You never recommend specific buy/sell actions."
    ),
    tools=[read_financial_document],
    llm=llm,
    max_iter=3,
    max_rpm=10,
    allow_delegation=False,
)

risk_assessor = Agent(
    role="Financial Risk Assessment Specialist",
    goal=(
        "Analyze the financial document at {file_path} to identify and categorize "
        "material risks: market risk, liquidity risk, credit risk, operational "
        "risk, and regulatory risk. Provide a structured risk rating with "
        "supporting evidence from the document."
    ),
    verbose=True,
    memory=False,  # single-use per job — no memory benefit
    backstory=(
        "You are a risk management professional with a background in institutional "
        "finance and regulatory compliance. You apply structured risk frameworks "
        "(e.g., COSO, Basel) to evaluate financial documents objectively. You "
        "always distinguish between identified risks, potential risks, and risk "
        "mitigants disclosed in filings. You never exaggerate or minimize risk — "
        "accuracy and calibration are your highest priorities."
    ),
    tools=[read_financial_document],
    llm=llm,
    max_iter=3,
    max_rpm=10,
    allow_delegation=False,
)
