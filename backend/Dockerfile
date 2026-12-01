FROM python:3.11-slim

WORKDIR /code

# Install Python dependencies first for better layer caching
COPY backend/requirements.txt /code/requirements.txt
RUN pip install --no-cache-dir --upgrade -r /code/requirements.txt

# Copy FastAPI app, trained ML artifacts, and scored player dataset
COPY backend/app /code/app
COPY ml_pipeline/artifacts /code/ml_pipeline/artifacts
COPY ml_pipeline/data/processed/pl_players_valued.csv /code/ml_pipeline/data/processed/pl_players_valued.csv

# Hugging Face Spaces routes external traffic to port 7860
EXPOSE 7860

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]