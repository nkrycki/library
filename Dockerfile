FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY database.py .
COPY sync.py .
COPY books.yml .

CMD ["python", "-m", "database.py"]