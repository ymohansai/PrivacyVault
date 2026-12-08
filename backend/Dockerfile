FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 privacyvault
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER privacyvault
ENV FLASK_ENV=production FLASK_APP=run.py
EXPOSE 8000
# Run `flask db upgrade` as a release step before starting new containers.
CMD ["gunicorn", "-c", "gunicorn.conf.py", "run:app"]
