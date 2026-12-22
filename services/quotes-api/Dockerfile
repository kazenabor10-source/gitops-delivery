FROM python:3.13-slim AS build
WORKDIR /build
RUN python -m venv --without-pip /venv
# Dependencies first: they change less often than the code, so this layer stays cached.
COPY requirements.txt .
RUN pip --python /venv/bin/python install --no-cache-dir --require-hashes -r requirements.txt
COPY src/ /app/

FROM python:3.13-slim
# pip is not needed at run time, and the libraries bundled inside it bring their own CVEs.
RUN pip uninstall --yes --root-user-action=ignore pip \
    && rm -rf /usr/local/lib/python3.13/ensurepip \
    && useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app
COPY --from=build /venv /venv
COPY --from=build /app /app
ENV PATH=/venv/bin:$PATH PYTHONPATH=/app PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
USER 10001
EXPOSE 8080
# Exec form, so uvicorn is PID 1 and receives SIGTERM.
CMD ["uvicorn", "quotes_api.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8080", "--no-access-log", "--timeout-graceful-shutdown", "20"]
