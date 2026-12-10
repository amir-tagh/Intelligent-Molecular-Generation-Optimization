# IMGO V8 Containerization

IMGO supports containerized execution using Apptainer
for GPU-enabled HPC environments.

## Container specifications

- Platform: IMGO v8.0.0
- Base operating system: Ubuntu 24.04
- Python: 3.11.18
- REINVENT4: 4.8.24
- ADMET-AI: 2.0.1
- PropProfiler: 0.2.1
- CUDA: 13.0 / 13.2
- Container format: Apptainer SIF
- Image size: approximately 6.1 GiB

## Architecture

The container includes three independent scientific environments:

- `/opt/imgo/envs/reinvent4`
- `/opt/imgo/envs/admet_ai`
- `/opt/imgo/envs/cns_mpo`

IMGO source code and configuration are installed under
`/opt/imgo`.

## Apptainer deployment

The `apptainer/` directory contains:

- `package_environments.sbatch`: scientific environment packaging
- `imgo_v8.def`: primary container definition
- `build_imgo_v8.sbatch`: HPC container build
- `imgo_v8_system_fix.def`: additional system dependencies
- `fix_imgo_v8.sbatch`: system dependency installation
- `run_imgo.sh`: container execution wrapper
- `imgo_v8.0.0.sif.sha256`: release image checksum

The Slurm build scripts use UF HyperGator-specific paths
and resource settings. Adapt these for other HPC systems.

## External resources

The following resources are mounted at runtime:

- Input molecules
- Output directories
- Commercial and ChEMBL databases
- LibInvent prior
- SCScore model
- Runtime configuration and caches

Model resources are not distributed with the container.

## Execution

Place the SIF image and execution wrapper together.

Set IMGO_DATA_ROOT to the directory containing the IMGO
inputs, configuration and external model resources.

Example, from an allocated GPU compute node:

    export IMGO_DATA_ROOT=/path/to/imgo
    export IMGO_IMAGE=/path/to/imgo_v8.0.0.sif

    bash run_imgo.sh full \
        inputs/molecules.txt \
        1000 \
        results/IMGO_V8 \
        cns \
        30 \
        --skip-commercial

## Validation status

Successfully validated on NVIDIA L4 GPUs:

- Standalone GPU execution in all three environments
- Scientific package imports
- LibInvent molecular generation
- ADMET-AI predictions
- MolGpKa predictions
- CNS, ADME and toxicity optimization
- CMOS V2 molecular prioritization
- Offline commercial screening and data integrity

ChEMBL API execution encountered a DNS resolution issue
during isolated container execution. External API access
requires appropriate runtime network configuration.

Full containerized checkpoint reproducibility has not
yet been confirmed.

## Docker

The repository also provides a Dockerfile and environment
specifications for Docker-based deployment.

The Docker image build has not yet been completed or validated.

## Distribution

The SIF image and packaged scientific environments are
maintained separately from the GitHub source repository.
Large binary artifacts are not tracked in Git.
