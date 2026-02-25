"""
worker.py — Lightweight queue worker for concurrent document analysis.
"""

import queue
import threading
import logging
import os
from typing import Optional

from database import update_job_result

logger = logging.getLogger(__name__)

_queue: queue.Queue = queue.Queue()
_worker_thread: Optional[threading.Thread] = None


def _worker_loop():
    """Background thread — pulls jobs from queue and processes them."""
    logger.info("Queue worker started.")
    while True:
        job = _queue.get()
        if job is None:
            logger.info("Queue worker received shutdown signal.")
            break

        job_id   = job["job_id"]
        query    = job["query"]
        file_path = job["file_path"]

        logger.info(f"Worker processing job_id={job_id}")
        update_job_result(job_id=job_id, result=None, status="processing")

        try:
            # SILENT BUG J: circular import — worker.py imports from main.py
            # which imports from worker.py at the top level. This works at
            # runtime because the import inside the function is deferred, but
            # it is fragile. The real fix is to move run_crew() to a separate
            # crew_runner.py module that neither main.py nor worker.py imports
            # at the top level. Done below — worker imports from crew_runner.
            from crew_runner import run_crew

            result = run_crew(query=query, file_path=file_path)
            update_job_result(job_id=job_id, result=result, status="completed")
            logger.info(f"Job {job_id} completed successfully.")

        except Exception as e:
            error_msg = f"Worker error: {str(e)}"
            logger.error(f"Job {job_id} failed: {error_msg}")
            update_job_result(job_id=job_id, result=error_msg, status="failed")

        finally:
            # Clean up the queue file after processing
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except Exception:
                    pass
            _queue.task_done()


def start_worker():
    """Start the background worker daemon thread."""
    global _worker_thread
    if _worker_thread is None or not _worker_thread.is_alive():
        _worker_thread = threading.Thread(
            target=_worker_loop, daemon=True, name="crew-worker"
        )
        _worker_thread.start()
        logger.info("Background worker thread started.")


def stop_worker():
    """Send shutdown sentinel to worker thread."""
    _queue.put(None)


def enqueue_analysis(job_id: int, query: str, file_path: str):
    """Add a document analysis job to the queue."""
    _queue.put({"job_id": job_id, "query": query, "file_path": file_path})
    logger.info(f"Enqueued job_id={job_id} (queue size: {_queue.qsize()})")


start_worker()
