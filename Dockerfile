FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /project
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd --create-home blog && mkdir /data && chown blog:blog /data
COPY . .
USER blog
ENV BLOG_DB=/data/blog.db COVERAGE_FILE=/tmp/.coverage PYTEST_ADDOPTS="-o cache_dir=/tmp/pytest_cache"
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
