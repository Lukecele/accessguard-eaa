FROM apify/actor-python:3.12

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir ".[apify]"

CMD ["python3", "-m", "accessguard.apify_main"]
