from fastapi import FastAPI
from fastapi.responses import JSONResponse

# 添加健康检查端点到现有的FastAPI应用
def add_health_check(app: FastAPI):
    @app.get("/health")
    async def health_check():
        return JSONResponse(
            status_code=200,
            content={
                "status": "healthy",
                "service": "video2txt-backend",
                "version": "1.0.0"
            }
        )

