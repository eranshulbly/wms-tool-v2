from fastapi import APIRouter

router = APIRouter(prefix="/api/v1/auth", tags=["user-auth"])


@router.get("", summary="Module status")
def module_status() -> dict:
    return {"module": "user_auth", "status": "ok"}
