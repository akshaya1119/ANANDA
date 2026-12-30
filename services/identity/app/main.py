from fastapi import FastAPI

from app.routers import auth, rbac, universities

app = FastAPI(title="ANANDA Identity Service")

app.include_router(auth.router)
app.include_router(universities.router)
app.include_router(rbac.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
