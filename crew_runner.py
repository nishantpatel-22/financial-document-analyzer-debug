"""
crew_runner.py — Isolated module that builds and runs the CrewAI crew.

Why a separate module?
  main.py imports worker.py (to enqueue jobs).
  worker.py needs to call run_crew().
  If run_crew() lives in main.py, worker.py importing main.py creates a
  circular import: main → worker → main.
  Moving run_crew() here breaks the cycle:
    main.py      imports crew_runner  (fine)
    worker.py    imports crew_runner  (fine)
    crew_runner  imports agents/tasks (fine — no back-reference to main/worker)
"""

from crewai import Crew, Process
from agents import financial_analyst, verifier, investment_advisor, risk_assessor
from task import (
    verification,
    analyze_financial_document as analyze_task,
    investment_analysis,
    risk_assessment,
)


def run_crew(query: str, file_path: str) -> str:
    """
    Build a fresh Crew and run it synchronously.
    Must be called from a thread, not directly from an async function,
    because CrewAI's LLM calls are blocking.
    """
    financial_crew = Crew(
        agents=[verifier, financial_analyst, investment_advisor, risk_assessor],
        tasks=[verification, analyze_task, investment_analysis, risk_assessment],
        process=Process.sequential,
        verbose=True,
    )
    result = financial_crew.kickoff(inputs={"query": query, "file_path": file_path})
    return str(result)
