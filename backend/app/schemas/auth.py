from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    phone: str = Field(..., description="11 位手机号")
    code: str = Field(..., description="短信验证码；开发环境固定 123456")


class UserResponse(BaseModel):
    user_id: str
    phone: str
