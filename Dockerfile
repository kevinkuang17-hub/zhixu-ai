# 家庭答题（独立系统，lq.aikstar.cn）—— 单独部署、单独发版，不跟 CRM 一起更新
# BASE 可换：国内服务器拉不到 Docker Hub 时，deploy.sh 会自动改用国内镜像站
ARG BASE=python:3.11-slim
FROM ${BASE}
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=Asia/Shanghai LQ_INSTANCE=/data/instance LQ_MEDIA_DIR=/app/instance/lq_media
# ffmpeg：作业视频 H.265 → H.264、AI 老师课合成视频；poppler-utils：PDF 课本出页图；libgl1 + libglib2.0-0：本机批改作业（RapidOCR）；
# tesseract：RapidOCR 用不了时退到它；fonts-wqy-zenhei：生成课件 / 壁纸里的中文字
RUN (sed -i 's#deb.debian.org#mirrors.aliyun.com#g' /etc/apt/sources.list.d/*.sources 2>/dev/null || true) \
    && apt-get update && apt-get install -y --no-install-recommends tzdata openssl ffmpeg poppler-utils libgl1 libglib2.0-0 \
       tesseract-ocr tesseract-ocr-chi-sim fonts-wqy-zenhei \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -i https://mirrors.aliyun.com/pypi/simple/ -r requirements.txt \
    || pip install --no-cache-dir -r requirements.txt
# 代码是最后一层、后面不再 RUN：升级只换代码时不用起临时容器（小内存服务器上曾卡在这一步 8 分钟+）。
# instance / data / backups / .env 由 .dockerignore 挡在镜像外；/data/instance、/app/instance/lq_media 由挂载卷自动建，程序启动时也会自己建。
COPY . /app
EXPOSE 5098
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python3 -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:5098/healthz',timeout=4)"
# LQ_WORKERS 个进程（默认 2；小内存服务器 deploy.sh 自动设 1）× 8 线程；后台任务（每日 AI 老师课 / 家庭打卡结算 / 周报）用文件锁只在其中一个进程里跑
CMD ["sh", "-c", "exec gunicorn -w ${LQ_WORKERS:-2} -k gthread --threads 8 -b 0.0.0.0:5098 --timeout 300 --access-logfile - lq_app:app"]
