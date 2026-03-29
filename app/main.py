from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi import FastAPI
from app.routes.api import router
import os

app = FastAPI(title="Document Intelligence Service")

app.include_router(router)

@app.exception_handler(RequestValidationError)
async def custom_validation_exception_handler(request, exc):
    errors = []

    for err in exc.errors():
        # Extract field name safely
        field = err.get("loc", [])[-1] if err.get("loc") else "unknown"

        # Try to extract structured error if from model_validator
        msg = err.get("msg", "")

        # If msg contains our custom error list
        if "Value error" in msg:
            try:
                import ast
                parsed = ast.literal_eval(msg.split("Value error, ")[-1])
                return JSONResponse(
                    status_code=422,
                    content={"detail": {"errors": parsed}},
                )
            except:
                pass

        errors.append({
            "field": field,
            "reason": msg
        })

    return JSONResponse(
        status_code=422,
        content={"detail": {"errors": errors}},
    )