FROM condaforge/miniforge3@sha256:006e761a6dcdb6e19e885c54616cad054c960a1191ce92fdf6fbbb9b34e9a279

LABEL org.opencontainers.image.title="IMGO"
LABEL org.opencontainers.image.version="8.0.0"
LABEL org.opencontainers.image.description="Intelligent Molecular Generation and Optimization"

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    curl \
    ca-certificates \
    build-essential \
    libglib2.0-0t64 libx11-6 libfontconfig1 libfreetype6 libcairo2 libgomp1 libxrender1 \
    libxext6 \
    libsm6 \
    libgl1 \
    util-linux \
    && rm -rf /var/lib/apt/lists/*

# Scientific environment specifications
COPY containers/environments/ /tmp/imgo-environments/

# Maintain three isolated scientific environments
RUN conda env create -f /tmp/imgo-environments/reinvent4.yml \
    && conda clean -afy

RUN conda env create -f /tmp/imgo-environments/admet_ai.yml \
    && conda clean -afy

RUN conda env create -f /tmp/imgo-environments/cns_mpo.yml \
    && conda clean -afy

# Install the exact validated REINVENT4 source
ARG REINVENT_COMMIT=3cf206ea5b385ac955dc44bbae6063b55ee31e0a

RUN git clone https://github.com/MolecularAI/REINVENT4.git /opt/REINVENT4 \
    && git -C /opt/REINVENT4 checkout "${REINVENT_COMMIT}"

# Apply the validated LibInvent GPU device correction
COPY patches/libinvent_cuda_device.patch /tmp/libinvent_cuda_device.patch

RUN git -C /opt/REINVENT4 apply --check /tmp/libinvent_cuda_device.patch \
    && git -C /opt/REINVENT4 apply /tmp/libinvent_cuda_device.patch \
    && /opt/conda/envs/reinvent4/bin/python -m pip install \
       --no-deps /opt/REINVENT4

# IMGO application
WORKDIR /opt/imgo

COPY scripts/ /opt/imgo/scripts/
COPY config/ /opt/imgo/config/
COPY tests/ /opt/imgo/tests/
COPY README.md LICENSE /opt/imgo/

# Portable runtime configuration
ENV IMGO_ROOT=/opt/imgo \
    IMGO_REINVENT_PY=/opt/conda/envs/reinvent4/bin/python \
    IMGO_ADMET_PY=/opt/conda/envs/admet_ai/bin/python \
    IMGO_PKA_PY=/opt/conda/envs/cns_mpo/bin/python \
    PYTHONPATH=/opt/imgo/scripts

# External resources and persistent data
RUN mkdir -p \
    /opt/imgo/inputs \
    /opt/imgo/results \
    /opt/imgo/databases \
    /opt/imgo/priors \
    /opt/imgo/scscore

CMD ["/bin/bash"]
