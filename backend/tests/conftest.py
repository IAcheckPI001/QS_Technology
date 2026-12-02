"""Cấu hình chung cho test: không đọc `backend/.env` của máy chạy.

Đặt trước khi module `app` được import để `Settings` chỉ dùng giá trị mặc định và biến môi
trường; test cần giá trị riêng thì tự đặt bằng monkeypatch hoặc `Settings(...)`.
"""
import os

os.environ.setdefault("APP_ENV_FILE", "")
# Bắt buộc trong Settings; test không kết nối thật nên dùng giá trị giả.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test")
