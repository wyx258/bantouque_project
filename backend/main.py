# backend/main.py
"""FastAPI 入口：路由、CORS、健康检查、聊天接口、静态页面。"""

import logging
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import settings
from backend.models.schemas import ChatRequest, ChatResponse, HealthResponse
from backend.services.chat_service import ChatService, LLMCallError
from backend.services.llm_client import get_llm_reason, is_effective_mock_mode, is_llm_available

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="AI Chatbot MVP", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

chat_service = ChatService()

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    _request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """400：请求参数校验失败。"""
    return JSONResponse(
        status_code=400,
        content={"detail": "请求参数错误", "errors": exc.errors()},
    )


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    """500：服务内部异常。"""
    logger.exception("未捕获异常")
    return JSONResponse(
        status_code=500,
        content={"detail": f"服务内部错误：{exc}"},
    )


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    """健康检查：验证服务状态与 Mock 模式开关。"""
    return HealthResponse(
        status="ok",
        mock_mode=is_effective_mock_mode(),
        llm_reason=get_llm_reason(),
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """聊天接口：接收用户消息，返回 AI 回复。"""
    try:
        result = await chat_service.chat(request.message, request.session_id)
        return ChatResponse(**result)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except LLMCallError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@app.get("/")
async def index() -> FileResponse:
    """返回前端聊天页面。"""
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="前端页面未找到")
    return FileResponse(index_file)


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.on_event("startup")
async def startup() -> None:
    mode = "Mock" if is_effective_mock_mode() else "真实 LLM"
    logger.info("AI Chatbot MVP 已启动 | 模式: %s | 端口: %s", mode, settings.port)
    if not settings.mock_mode and not is_llm_available():
        logger.warning(
            "MOCK_MODE=false 但未配置有效 LLM_API_KEY，已自动使用 Mock 模式（无需等待远程 API）"
        )


if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
