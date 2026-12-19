"""全局配置：全部从环境变量（.env）读取。"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # 数据库与队列
    database_url: str = "postgresql+psycopg2://aiget:aiget@db:5432/aiget"
    redis_url: str = "redis://redis:6379/0"

    # 登录
    jwt_secret: str = "change-me"
    jwt_days: int = 30
    # console：验证码打印在后端日志里（测试用）；aliyun：用阿里云短信发送
    sms_mode: str = "console"
    aliyun_access_key_id: str = ""
    aliyun_access_key_secret: str = ""
    aliyun_sms_sign: str = ""
    aliyun_sms_template: str = ""

    # 大模型（任何兼容 OpenAI 接口的国内模型：DeepSeek、通义千问、豆包等）
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"

    # 抖音采集
    browser_profile_dir: str = "/data/profiles"   # 每个用户一个浏览器登录目录
    debug_dir: str = "/data/debug"                # 出错时的截图
    headless: bool = True
    max_videos_per_keyword: int = 8
    max_comment_pages: int = 5
    max_unscreened_leads: int = 500              # 未核验线索超过此数就暂停新采集
    min_score: int = 70                           # 高意向分数线

    # 新用户赠送留资点数
    signup_credits: int = 50


settings = Settings()
