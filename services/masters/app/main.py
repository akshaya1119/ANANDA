from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.routers import categories, colleges, courses, exam_centres, subjects
from app.tenancy import UnknownUniversityError

app = FastAPI(title="ANANDA Masters Service")

app.include_router(courses.router)
app.include_router(courses.papers_router)
app.include_router(colleges.router)
app.include_router(exam_centres.router)
app.include_router(categories.router)
app.include_router(subjects.router)


@app.exception_handler(UnknownUniversityError)
def unknown_university(request: Request, exc: UnknownUniversityError) -> JSONResponse:
    return JSONResponse(
        status_code=403, content={"detail": f"University '{exc}' is not configured"}
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
