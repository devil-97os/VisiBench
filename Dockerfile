FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg MPLCONFIGDIR=/tmp/visibench-mpl OPENBLAS_NUM_THREADS=1
WORKDIR /app
COPY requirements-core.lock .
RUN pip install --no-cache-dir --only-binary=:all: -r requirements-core.lock && useradd -m -u 10001 judge && mkdir /app/output && chown judge:judge /app/output
RUN pip install --no-cache-dir pytest==8.4.2 iniconfig==2.3.1 pluggy==1.7.0 Pygments==2.21.0
COPY tests tests
COPY visibench visibench
COPY submission_tools/mutations.py submission_tools/replay.py submission_tools/recorded_checksums.json submission_tools/
ENV VISIBENCH_QA_REGISTRY=/app/output/.qa_registry.json
COPY dataset_factory dataset_factory
COPY submission_tools/demo.py submission_tools/demo.py
COPY submission/model_evaluation submission/model_evaluation
USER judge
ENTRYPOINT ["python","-m","submission_tools.demo"]
CMD ["demo"]

