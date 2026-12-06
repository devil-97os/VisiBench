ARG APP_BASE=ai-api:latest
FROM ${APP_BASE}
USER root
ARG TORCH_INDEX=cu128
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/${TORCH_INDEX} torch==2.9.1 torchvision==0.24.1 && pip install --no-cache-dir transformers==4.57.6 peft==0.18.0 accelerate==1.12.0 num2words==0.5.14 psutil
ENV HF_HUB_OFFLINE=1 VISIBENCH_ML_PYTHON=/usr/local/bin/python OMP_NUM_THREADS=4
USER judge
