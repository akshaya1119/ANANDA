from fastapi import FastAPI

from app.routers import categories, colleges, courses, exam_centres

app = FastAPI(title="ANANDA Masters Service")

app.include_router(courses.router)
app.include_router(courses.papers_router)
app.include_router(colleges.router)
app.include_router(exam_centres.router)
app.include_router(categories.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
