from fastapi import FastAPI, File, UploadFile, Form, HTTPException
import os
import uuid
import asyncio
from concurrent.futures import ThreadPoolExecutor

from database import init_db, save_job, update_job_result
from worker import enqueue_analysis
from crew_runner import run_crew   # crew logic now in its own module

app = FastAPI(title="Financial Document Analyzer")

init_db()

_max_workers = int(os.getenv("MAX_WORKERS", "2"))
executor = ThreadPoolExecutor(max_workers=_max_workers)


@app.get("/")
async def root():
    return {"message": "Financial Document Analyzer API is running"}


@app.post("/analyze")
async def analyze_document_endpoint(
    file: UploadFile = File(...),
    query: str = Form(default="Analyze this financial document for investment insights"),
    use_queue: bool = Form(default=False),
):
    file_id = str(uuid.uuid4())
    file_path = f"data/financial_document_{file_id}.pdf"
    job_id = None

    try:
        os.makedirs("data", exist_ok=True)

        if not file.filename or not file.filename.lower().endswith(".pdf"):
            raise HTTPException(
                status_code=400,
                detail="Only PDF files are supported. Please upload a .pdf file."
            )

        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)

        if os.path.getsize(file_path) == 0:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        if not query or not query.strip():
            query = "Analyze this financial document for investment insights"
        else:
            query = query.strip()

        job_id = save_job(file_id=file_id, filename=file.filename, query=query)

        if use_queue:
            # Rename to a queue path so finally block doesn't delete it
            queue_path = f"data/queue_{file_id}.pdf"
            os.rename(file_path, queue_path)
            enqueue_analysis(job_id=job_id, query=query, file_path=queue_path)
            return {
                "status": "queued",
                "job_id": job_id,
                "message": f"Job enqueued. Poll /status/{job_id} for results.",
                "query": query,
                "file_processed": file.filename,
            }
        else:
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                executor, run_crew, query, file_path
            )
            update_job_result(job_id=job_id, result=response, status="completed")
            return {
                "status": "success",
                "job_id": job_id,
                "query": query,
                "analysis": response,
                "file_processed": file.filename,
            }

    except HTTPException:
        raise

    except Exception as e:
        if job_id is not None:
            update_job_result(job_id=job_id, result=str(e), status="failed")
        raise HTTPException(
            status_code=500,
            detail=f"Error processing financial document: {str(e)}",
        )

    finally:
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass


@app.get("/status/{job_id}")
async def get_job_status(job_id: int):
    from database import get_job
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
