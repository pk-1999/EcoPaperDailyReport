import os
from dotenv import load_dotenv
from config.topics import TOPICS

# 加载 .env 文件
load_dotenv()

class Config:
    # 搜索主题配置
    TOPICS = TOPICS

    # 调试模式
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"       # 调试模式：禁用数据库更新、博客发布等功能

    # LLM 设置
    LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11444/v1")
    LLM_API_KEY = os.getenv("LLM_API_KEY", "lm-studio")
    LLM_MODEL_NAME = os.getenv("LLM_MODEL_NAME", "qwen3-next-80b-a3b-instruct-mlx")

    # Embedding 设置
    EMBEDDING_API_URL = os.getenv("EMBEDDING_API_URL", "http://localhost:11444/v1")
    EMBEDDING_MODEL_NAME = os.getenv("EMBEDDING_MODEL_NAME", "text-embedding-qwen3-embedding-8b")

    # 数据库设置
    DB_PATH = os.getenv("DB_PATH", "data/papers.db")
    VECTOR_DB_PATH = os.getenv("VECTOR_DB_PATH", "data/vector_db")

    # 搜索设置
    MAX_PAPERS = 6     # (已弃用，请使用 FETCH_LIMIT)
    FETCH_LIMIT = 10   # API 每次请求获取的原始论文数量 (增大此值以确保能覆盖到近期文献)
    MAX_PAPERS_FINAL = 5  # LLM 最终筛选后保留的论文数

    # 博客发布设置
    BLOG_PUBLISH_ENABLED = os.getenv("BLOG_PUBLISH_ENABLED", "false").lower() == "true"
    REPO_PATH = os.getenv("BLOG_REPO_PATH")
    POSTS_DIR = os.getenv("BLOG_POSTS_DIR", "src/content/posts")
    GIT_BRANCH = "main"

    # Semantic Scholar 设置
    SEMANTIC_SCHOLAR_API_KEY = os.getenv("SEMANTIC_SCHOLAR_API_KEY", "")
    # Elsevier 设置
    ELSEVIER_API_KEY = os.getenv("ELSEVIER_API_KEY", "")
    
    # Google PSE 设置
    GOOGLE_PSE_API_KEY = os.getenv("GOOGLE_PSE_API_KEY", "")
    GOOGLE_PSE_CX = os.getenv("GOOGLE_PSE_CX", "")

    # Cache 设置
    CACHE_DIR = os.getenv("CACHE_DIR", "data/cache")
    CACHE_EXPIRY_DAYS = int(os.getenv("CACHE_EXPIRY_DAYS", "7"))    # 缓存过期天数
    CACHE_MIN_PAPER = int(os.getenv("CACHE_MIN_PAPER", "4"))        # 触发更新的最小未读论文数
    CACHE_RETENTION_DAYS = int(os.getenv("CACHE_RETENTION_DAYS", "100")) # 缓存条目保留天数

    # Prompt 模板
    SYSTEM_PROMPT = "你是一名从事TOPIC专业研究的博士生。你的任务是将今日新发布的英文论文摘要总结，形成一份中文日报，方便您的博士生导师快速浏览，知晓当前的学术前沿研究内容。"