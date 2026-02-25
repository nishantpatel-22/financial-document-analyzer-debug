import os
from dotenv import load_dotenv
load_dotenv()

from crewai_tools import SerperDevTool
from crewai.tools import tool
from langchain_community.document_loaders import PyPDFLoader

search_tool = SerperDevTool()


@tool("financial_document_reader")
def read_financial_document(path: str = "data/sample.pdf") -> str:
    """
    Reads and extracts text content from a PDF financial document.
    Args:
        path: Path to the PDF file. Defaults to 'data/sample.pdf'.
    Returns:
        Full text content of the financial document as a single string.
    """
    # SILENT BUG A: agent could receive unresolved placeholder "{file_path}" as
    # the path string if crew input interpolation fails — catch it explicitly
    if not path or path.strip() in ("", "{file_path}", "{path}"):
        return "ERROR: No valid file path provided. Received placeholder or empty string."

    if not os.path.exists(path):
        return f"ERROR: File not found at path: {path}"

    # SILENT BUG B: path traversal guard — stops agents being tricked into
    # reading files outside the data/ directory (e.g. ../../etc/passwd)
    abs_path = os.path.abspath(path)
    allowed_dir = os.path.abspath("data")
    if not abs_path.startswith(allowed_dir):
        return "ERROR: Access denied. Files must be inside the data/ directory."

    try:
        loader = PyPDFLoader(file_path=path)
        docs = loader.load()

        # SILENT BUG C: PyPDFLoader can return None or [] on corrupt PDFs
        if not docs:
            return "WARNING: Document appears to be empty or unreadable."

        full_report = ""
        for data in docs:
            content = data.page_content
            if not content:
                continue
            while "\n\n\n" in content:
                content = content.replace("\n\n\n", "\n\n")
            full_report += content + "\n"

        return full_report.strip() if full_report.strip() else "WARNING: Document appears to be empty or unreadable."

    except Exception as e:
        return f"ERROR reading PDF: {str(e)}"


@tool("investment_analyzer")
def analyze_investment(financial_document_data: str) -> str:
    """
    Processes financial document text to support investment analysis.
    Args:
        financial_document_data: Raw text extracted from a financial document.
    Returns:
        Cleaned financial data ready for investment analysis.
    """
    if not financial_document_data or len(financial_document_data) < 50:
        return "Insufficient data provided for investment analysis."
    processed = " ".join(financial_document_data.split())
    return f"Processed financial data for analysis ({len(processed)} chars):\n\n{processed[:4000]}"


@tool("risk_assessor")
def create_risk_assessment(financial_document_data: str) -> str:
    """
    Processes financial document text to support risk assessment.
    Args:
        financial_document_data: Raw text extracted from a financial document.
    Returns:
        Cleaned financial data ready for risk analysis.
    """
    if not financial_document_data or len(financial_document_data) < 50:
        return "Insufficient data provided for risk assessment."
    processed = " ".join(financial_document_data.split())
    return f"Risk assessment input data ({len(processed)} chars):\n\n{processed[:4000]}"
