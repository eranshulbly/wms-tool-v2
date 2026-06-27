from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/inventory", tags=["inventory"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "inventory", "status": "ok"}
