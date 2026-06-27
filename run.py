"""
PyCharm / IDE 一键启动入口

用法：在 PyCharm 中右键本文件 → Run 'run'
或在项目根目录执行：python run.py
"""
import uvicorn

from backend.config import settings

if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
