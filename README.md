# Intelligent Molecular Generation & Optimization — V8

![License](https://img.shields.io/badge/License-MIT-blue.svg)
![Python](https://img.shields.io/badge/Python-3.11-blue.svg)
![Version](https://img.shields.io/badge/Version-8.0.0-green.svg)
![Platform](https://img.shields.io/badge/Platform-Linux-lightgrey.svg)
![GPU](https://img.shields.io/badge/Acceleration-CUDA-76B900.svg)

An integrated AI-driven computational drug discovery platform for
scaffold-based molecular generation, molecular property prediction,
multiparameter optimization, diversity-aware compound selection,
commercial compound screening, ChEMBL bioactivity intelligence,
and recoverable computational execution.

The platform integrates REINVENT4 LibInvent with cheminformatics,
machine learning-based ADMET prediction, synthetic complexity
assessment, configurable molecular optimization, and commercial
chemical library screening to accelerate the discovery of
drug-like small molecules.

## Key Features

- Automated parent molecule standardization.
- Scaffold extraction and attachment-site design.
- REINVENT4 LibInvent molecular generation.
- Molecular validity and uniqueness filtering.
- Drug-likeness assessment using QED.
- Synthetic accessibility and synthetic complexity scoring.
- ESOL and ADMET-AI solubility prediction.
- Machine learning-based ADMET prediction.
- GPU-accelerated pKa prediction.
- CNS and blood-brain barrier desirability assessment.
- ADME and toxicity desirability scoring.
- Configurable multiparameter optimization.
- Diversity-aware molecular selection for each parent compound.
- Automated molecular library analysis and visualization.
- Local GPU and Slurm-based HPC execution.
- Commercial screening across eight enabled vendor libraries.
- Stereochemistry-aware exact molecular matching.
- ECFP-based structural analog identification.
- Persistent SQLite cache and interrupted-session recovery.
- Configurable commercial screening and remote submission limits.
- Commercial annotation of CMOS V2 selected molecules.

- Adaptive molecular sampling and bounded GPU memory recovery.
- Persistent generation checkpoints and random state recovery.
- Batch-level ADMET-AI and MolGpKa prediction checkpoints.
- Dependency-aware optimization stage recovery.
- Atomic output writing and checkpoint integrity verification.
- Concurrent execution protection.
- ChEMBL exact molecular matching and structural similarity screening.
- Bioactivity, biological target, assay and publication annotation.
- Release-aware ChEMBL SQLite caching.
- Configurable runtime paths and pinned model resources.

## Platform Architecture

```mermaid
flowchart TD
    A[Parent Molecules] --> B[Input Standardization]
    B --> C[Scaffold Extraction and Attachment Sites]
    C --> D[REINVENT4 LibInvent]
    D --> E[Molecular Filtering]
    E --> F[ESOL and ADMET-AI]
    F --> G[pKa Prediction]
    G --> H[CNS Desirability]
    H --> I[ADME Scoring]
    I --> J[Toxicity Scoring]
    J --> K[CMOS V2 Intrinsic Scoring]
    K --> L[Diversity-Aware Selection]
    L --> M[Prioritized Molecular Library]
    M --> N[Library Analysis and Visualization]
    M --> O[Optional Commercial Screening]
    O --> P[Exact Molecular Matching]
    O --> Q[Structural Analog Identification]
    O <--> R[Persistent SQLite Cache]
    P --> S[CMOS V2 Commercial Integration]
    Q --> S
    S --> T[Commercially Annotated Molecular Library]
    M --> U[Optional ChEMBL Screening]
    U --> V[Exact Matches and Structural Analogs]
    U <--> W[Release-Aware ChEMBL Cache]
    V --> X[Bioactivity and Target Extraction]
    X --> Y[Evidence Integration]
    T --> Y
    M --> Y
    Y --> Z[Evidence-Annotated Molecular Library]
    REC[Checkpoint and Recovery Infrastructure] -.-> D
    REC -.-> F
    REC -.-> G
    REC -.-> H
    REC -.-> K
```

## Installation

The platform uses three independent computational environments
to isolate dependencies.

| Environment | Function |
|---|---|
| reinvent4 | Molecular generation and optimization |
| admet_ai | ADMET and solubility prediction |
| cns_mpo | Molecular pKa prediction |

See the [Complete Installation Guide](docs/INSTALLATION.md)
for detailed setup instructions, external model acquisition,
CUDA compatibility and runtime configuration.

### Quick Start

Clone the repository:

```bash
git clone https://github.com/amir-tagh/Intelligent-Molecular-Generation-Optimization.git
cd Intelligent-Molecular-Generation-Optimization
```

Create the computational environments:

```bash
conda env create -f environments/reinvent4.yml
conda env create -f environments/admet_ai.yml
conda env create -f environments/cns_mpo.yml
```

Obtain the external pretrained models and apply the
LibInvent CUDA compatibility patch as described in the
installation guide.

Configure the runtime:

```bash
cp config/runtime.example.conf config/runtime.conf
```

The environment specifications were exported from the
working development environments. Fresh installation
and independent deployment remain to be validated.

## Input Format

Whitespace-delimited SMILES files contain a molecular SMILES
followed by an optional compound identifier.

```text
CC(=O)Oc1ccccc1C(=O)O Aspirin
CC(C)Cc1ccc(C(C)C(=O)O)cc1 Ibuprofen
```

The generation module also supports CSV input.

Public example molecules are provided in
[examples/example_hits.txt](examples/example_hits.txt).

## Execution

### Runtime Configuration

V8 supports configurable installation and interpreter paths.

| Environment variable | Purpose |
|---|---|
| IMGO_ROOT | Platform installation directory |
| IMGO_REINVENT_PY | REINVENT4 Python interpreter |
| IMGO_ADMET_PY | ADMET-AI Python interpreter |
| IMGO_PKA_PY | MolGpKa Python interpreter |

The original HyperGator paths remain the default configuration.
For independent installations, set these variables to the
appropriate absolute paths.

External model revisions and checksums are recorded in
[Model Manifest](config/model_manifest.json).

### Local GPU Execution

Requires compatible GPU hardware, CUDA drivers, scientific
environments and pretrained models.

```bash
bash scripts/run_reinvent_v8.sh full \
    examples/example_hits.txt \
    100 results/v8/example cns 10
```

### HPC Execution

```bash
sbatch \
    --account=YOUR_ACCOUNT \
    --partition=YOUR_GPU_PARTITION \
    scripts/run_reinvent_v8.sh full \
    examples/example_hits.txt \
    1000 results/v8/example_hpc cns 30
```

| Argument | Description |
|---|---|
| full | Integrated generation and optimization mode |
| Input | Input molecular library |
| N | Target number of molecules per parent |
| Output | Output directory |
| Profile | Optimization profile |
| Select | Number of selected molecules per parent |

The requested generation count is a target. Sampling exhaustion
and incomplete generation are explicitly reported.

### Recovery and Restart

Restart an interrupted run using the same command,
configuration and output directory.

Completed generation checkpoints, prediction batches and
optimization stages are reused when their integrity and
configuration checks pass.

### Container Deployment

Docker and Apptainer deployment are under development.
Container-based execution has not yet been validated.

## Computational Modules

| Module | Function |
|---|---|
| scripts/scaffold_libinvent_v5_devicefix.py | Scaffold-based molecular generation |
| scripts/cumulative_score.py | Legacy CMOS V1 scoring used by the generation module |
| scripts/molecular_admet.py | ESOL and ADMET-AI prediction |
| scripts/molecular_pka.py | GPU-accelerated pKa prediction |
| scripts/molecular_cns.py | CNS desirability scoring |
| scripts/molecular_adme.py | ADME desirability scoring |
| scripts/molecular_toxicity.py | Toxicity desirability scoring |
| scripts/cumulative_score_v2.py | CMOS V2 optimization and selection |
| scripts/run_reinvent_v6.sh | Integrated computational workflow |
| analysis/analyze_reinvent_comprehensive.py | Comprehensive library analysis |
| analysis/analyze_reinvent_rgroups_v5.py | R-group analysis |
| analysis/compare_cmos_versions.py | CMOS benchmarking |
| analysis/plot_cmos_benchmark.py | Benchmark visualization |

## Cumulative Molecular Optimization Score (CMOS V2)

CMOS V2 integrates ten molecular optimization components.

| Component | Default CNS weight |
|---|---:|
| Drug-likeness (QED) | 10% |
| Synthetic accessibility | 10% |
| Synthetic complexity | 10% |
| Parent molecular similarity | 10% |
| Structural diversity | 15% |
| Solubility | 10% |
| CNS desirability | 10% |
| Blood-brain barrier desirability | 5% |
| ADME desirability | 5% |
| Toxicity desirability | 15% |
| **Total** | **100%** |

Intrinsic molecular desirability is calculated from the
non-diversity components. Structural diversity is incorporated
during greedy, per-parent compound selection using Morgan
fingerprints and Tanimoto similarity.

CMOS V2 is a post-generation prioritization framework,
not a reinforcement learning reward function.

### Optimization Profiles

| Profile | Application |
|---|---|
| cns | CNS-oriented molecular optimization |
| cns_safety | Safety-oriented CNS optimization |
| general | General molecular optimization |
| oral | Oral drug discovery |
| experimental | Experimental compound prioritization |

The default cns and cns_safety profiles currently use
identical weights.

Profiles and sensitivity configurations are defined in:

- [Optimization profiles](config/optimization_profiles.json)
- [CNS sensitivity profiles](config/cns_sensitivity_profiles.json)

See the [CMOS Documentation](docs/CMOS_DOCUMENTATION.md)
for additional methodological details.


## Commercial Compound Screening

Introduced in V7 and retained in V8, commercial catalog
screening is performed through SwissSimilarity.

Supported commercial libraries:

- Enamine
- ChemBridge
- ChemDiv
- Life Chemicals
- Maybridge
- SPECS
- Asinex
- Otava

The default profile uses Enamine and ChemBridge.

### Full V8 Pipeline

    bash scripts/run_reinvent_v8.sh full examples/example_hits.txt 100 results/v8/example cns 10

### Commercial-Only Screening

    bash scripts/run_reinvent_v8.sh commercial-only results/v8/example/cmos/CMOS_V2_selected.csv results/v8/commercial --libraries Enamine ChemBridge

### Remote Screening

    bash scripts/run_reinvent_v8.sh commercial-only tests/commercial_screening/mock_cmos.csv results/v8/remote --libraries Enamine --allow-remote --maximum-new-jobs 1

Remote submissions are disabled by default.

V7 preserves the original CMOS V2 scores and selection rankings
and adds 21 commercial screening annotations.

The original V7 implementation was validated on HyperGator
through offline, controlled live, recovery, full pipeline,
and data integrity tests.

The portable launcher has passed Bash syntax validation.
Independent end-to-end deployment remains unvalidated.

See the [Commercial Screening Documentation](docs/COMMERCIAL_SCREENING.md)
for detailed configuration, usage, outputs, and limitations.

## V8 Computational Recovery

V8 extends the validated V7 scientific workflow with persistent
recovery infrastructure while retaining the CMOS V2 scoring
methodology and commercial screening algorithms.

| Component | Recovery mechanism |
|---|---|
| Molecular generation | Per-parent checkpoints and adaptive sampling |
| GPU memory exhaustion | Bounded retries and reduced sampling batches |
| ADMET-AI | Persistent prediction batches |
| MolGpKa | Persistent prediction batches |
| CNS, ADME and toxicity | Dependency-aware stage checkpoints |
| CMOS V2 | Configuration and output integrity verification |
| Commercial screening | Persistent cache and session recovery |
| ChEMBL screening | Release-aware API response caching |

Checkpoint compatibility is determined by configuration,
input and dependency fingerprints. Completed outputs are
validated before reuse.

## ChEMBL Molecular and Bioactivity Screening

V8 introduces optional integration with the ChEMBL REST API.

The screening workflow includes:

- Canonical SMILES and InChIKey matching.
- Stereochemistry-aware molecular identity classification.
- Configurable structural similarity screening.
- Retrieval of reported IC50, EC50, Ki and Kd measurements.
- Biological target and organism annotation.
- Assay confidence and experimental metadata.
- Publication titles, DOI and PubMed identifiers.
- Release-aware SQLite caching, pagination and bounded retries.
- Non-destructive integration with the original CMOS V2 library.

### Full Pipeline with ChEMBL

```bash
bash scripts/run_reinvent_v8.sh full \
    examples/example_hits.txt \
    100 results/v8/full_chembl cns 10 \
    --enable-chembl \
    --chembl-minimum-similarity 60 \
    --chembl-maximum-analogs 20 \
    --chembl-minimum-assay-confidence 8
```

### ChEMBL-Only Screening

```bash
bash scripts/run_reinvent_v8.sh chembl-only \
    results/v8/example/cmos/CMOS_V2_selected.csv \
    results/v8/chembl_only \
    --chembl-minimum-similarity 60 \
    --chembl-maximum-analogs 20
```

### ChEMBL Configuration

| Parameter | Default |
|---|---:|
| Minimum similarity | 60% |
| Maximum structural analogs per query | 20 |
| Minimum assay confidence for high-confidence annotation | 8 |

Exact and special molecular matches are retained separately
from the structural analog limit.

ChEMBL similarity thresholds use a 0–100 scale, whereas
commercial screening thresholds use a 0–1 scale.
The underlying similarity scores are not necessarily equivalent.

Enabling ChEMBL authorizes read-only external API requests.
Only submit molecular structures authorized for external
transmission.

ChEMBL integration adds 18 annotations without modifying
original molecular properties, CMOS V2 scores or selection ranks.
When both screening modules are enabled, the final library
contains 39 additional commercial and ChEMBL annotations.

Structural similarity does not establish biological activity.
Reported measurements apply to the corresponding database
compounds and experimental conditions.

## Repository Structure

```text
Intelligent-Molecular-Generation-Optimization/
├── scripts/
│   ├── run_reinvent_v6.sh
│   ├── run_reinvent_v7.sh
│   ├── run_reinvent_v8.sh
│   ├── run_reinvent_v8_core.sh
│   ├── run_reinvent_v8_chembl.sh
│   ├── v8/
│   │   ├── core/
│   │   ├── generation/
│   │   ├── optimization/
│   │   └── chembl/
│   ├── commercial/
│   ├── scaffold_libinvent_v5_devicefix.py
│   ├── cumulative_score.py
│   ├── cumulative_score_v2.py
│   ├── molecular_admet.py
│   ├── molecular_pka.py
│   ├── molecular_cns.py
│   ├── molecular_adme.py
│   └── molecular_toxicity.py
├── analysis/
│   ├── analyze_reinvent_comprehensive.py
│   ├── analyze_reinvent_rgroups_v5.py
│   ├── compare_cmos_versions.py
│   └── plot_cmos_benchmark.py
├── config/
│   ├── commercial_sources.json
│   ├── model_manifest.json
│   ├── optimization_profiles.json
│   ├── cns_sensitivity_profiles.json
│   └── runtime.example.conf
├── environments/
│   ├── reinvent4.yml
│   ├── admet_ai.yml
│   └── cns_mpo.yml
├── patches/
│   ├── libinvent_cuda_device.patch
│   └── patch_morgan_generator.py
├── examples/
│   └── example_hits.txt
├── tests/
│   ├── commercial_screening/
│   └── v8/
├── docs/
│   ├── COMMERCIAL_SCREENING.md
│   ├── INSTALLATION.md
│   ├── CMOS_DOCUMENTATION.md
│   ├── README_V3.md
│   └── images/
├── legacy/
├── CITATION.cff
├── THIRD_PARTY_NOTICES.md
├── LICENSE
└── README.md
```

## Output Files

The integrated workflow produces:

```text
results/example/
├── generation/
├── admet/
├── cmos/
│   ├── CMOS_V2.csv
│   ├── CMOS_V2_selected.csv
│   ├── CMOS_V2_selected.smi
│   └── CMOS_V2.summary.json
├── optimization_profiles.json
└── Final_Property_Comparison.csv
```

The selected CSV contains molecular structures,
predicted properties, optimization scores and selection ranks.

The selected SMILES file provides the prioritized molecular
library for downstream computational and experimental studies.

### Additional V8 Outputs

| Output | Purpose |
|---|---|
| stage_checkpoints/ | Optimization stage recovery |
| admet/admet_checkpoints/ | ADMET prediction recovery |
| admet/pka_checkpoints/ | pKa prediction recovery |
| chembl/ChEMBL_Matches.csv | Molecular matches and structural analogs |
| chembl/ChEMBL_Query_Summary.csv | Screening coverage |
| chembl/ChEMBL_Bioactivities.csv | Reported bioactivity measurements |
| chembl/ChEMBL_Bioactivity_Summary.csv | Bioactivity coverage |
| final/CMOS_V2_ChEMBL_Annotated.csv | Evidence-annotated selected library |

ChEMBL outputs are generated when ChEMBL screening is enabled.

## Validation and Reproducibility

The original V6 computational workflow was executed on
the University of Florida HyperGator HPC infrastructure.

The repository provides:

- Exported computational environment specifications.
- Configurable runtime and optimization parameters.
- A version-specific LibInvent CUDA compatibility patch.
- Automated library analysis and benchmarking modules.
- Public example molecular inputs.

The reorganized portable launcher has passed Bash syntax
validation. Independent end-to-end deployment, fresh
environment installation and the public example runs
have not yet been validated.

### V8 Validation on HyperGator

| Benchmark | Result |
|---|---|
| Large-scale molecular generation | 8,000 unique molecules across eight parents |
| Real generation interruption and recovery | Passed |
| ADMET prediction benchmark | 8,000 molecules |
| Cross-node prediction checkpoint reuse | Passed |
| Integrated V8 pipeline benchmark | 30 generated molecules |
| Initial integrated runtime | 150 seconds |
| Restart runtime | 53 seconds |
| Restart speedup | 2.83x |
| Runtime reduction | 64.7% |
| Restart output integrity | 14 identical CSV checksums |
| ChEMBL positive and negative controls | Passed |
| Concurrent output-directory lock test | Passed |

The large-scale generation and ADMET benchmarks are distinct
from the smaller integrated V8 pipeline benchmark.

The integrated restart reused completed computational stages
and cached screening responses. It did not include new
commercial screening submissions.

Independent installation, complete large-scale V8 execution
and container runtime validation remain pending.

## Limitations

- Predicted molecular properties require experimental validation.
- RNA binding affinity is not currently an optimization objective.
- Predicted pKa is excluded from active CMOS V2 optimization.
- Synthetic accessibility does not establish synthetic feasibility.
- Commercial catalog matches do not establish current stock availability.
- Absence of returned exact matches does not establish catalog absence.
- Large-scale remote screening and concurrency remain unvalidated.
- CPU-only execution has not been validated.
- ChEMBL coverage depends on database content and API availability.
- Structural analog activity cannot be assigned to generated molecules.
- Container deployment remains unvalidated.
- Diversity-aware selection is performed per parent molecule.
- Global uniqueness across different parent selections is not guaranteed.

Proprietary molecular structures, unpublished benchmark
results, pretrained model weights and computational outputs
are not distributed with this repository.

## Documentation

- [Installation Guide](docs/INSTALLATION.md)
- [CMOS Methodology](docs/CMOS_DOCUMENTATION.md)
- [Commercial Screening](docs/COMMERCIAL_SCREENING.md)
- [Historical V3 Documentation](docs/README_V3.md)
- [Legacy Code](legacy/README.md)
- [Third-Party Notices](THIRD_PARTY_NOTICES.md)

## Citation

Citation metadata is available in [CITATION.cff](CITATION.cff).

Please also cite the original publications associated with
REINVENT4, RDKit, SCScore, ADMET-AI and other external methods
used in your research.

## License

The original repository software is distributed under the
[MIT License](LICENSE).

External software and pretrained models remain subject to
their respective upstream licensing requirements.

See [Third-Party Notices](THIRD_PARTY_NOTICES.md).

---

## Containerized Deployment

IMGO V8 provides GPU-enabled Apptainer deployment with
three isolated scientific environments for molecular
generation, ADMET prediction and pKa prediction.

The Apptainer container has been built and validated on
NVIDIA L4 GPUs through molecular optimization and offline
commercial screening.

Build recipes, execution scripts, deployment requirements
and validation status are available in the
[Containerization Documentation](containers/README.md).

A Docker build recipe is also provided for future deployment.

## Continuous Integration and Software Quality

[![CI](https://github.com/amir-tagh/Intelligent-Molecular-Generation-Optimization/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/amir-tagh/Intelligent-Molecular-Generation-Optimization/actions/workflows/ci.yml)
[![Security Audit](https://github.com/amir-tagh/Intelligent-Molecular-Generation-Optimization/actions/workflows/security.yml/badge.svg?branch=main)](https://github.com/amir-tagh/Intelligent-Molecular-Generation-Optimization/actions/workflows/security.yml)
![Tests](https://img.shields.io/badge/Tests-68%20passed-brightgreen)
![Coverage](https://img.shields.io/badge/V8%20Coverage-50.72%25-blue)
![Python](https://img.shields.io/badge/Python-3.11-blue)

IMGO uses GitHub Actions for automated CPU-based software
validation, Python and shell syntax checks, configuration
validation, unit testing, and dependency security auditing.

Initial CI benchmark:

| Metric | Result |
|---|---:|
| Automated tests | 68 |
| Passed | 68 |
| Failed | 0 |
| Skipped | 0 |
| V8 line coverage | 50.72% |
| Test execution | 4.13 seconds |
| Total CI execution | 63 seconds |

Test count and coverage badges represent the initial CI benchmark.
GPU-intensive scientific validation remains separate and is
performed using Slurm and Apptainer on HiPerGator.

### Continuous Delivery

IMGO provides four GitHub Actions workflows:

| Workflow | Purpose | Trigger |
|---|---|---|
| ci.yml | Automated testing and source validation | Push and pull request |
| security.yml | Python dependency vulnerability auditing | Push, pull request and weekly |
| container.yml | Docker construction and GHCR publication | Manual |
| release.yml | Versioned source releases and SHA256 checksums | Version tag |

Container delivery and release publication require successful
CI and security checks for the same source commit.

To trigger a Docker validation build:

    gh workflow run container.yml --ref main -f publish=false

To build, validate and publish the container:

    gh workflow run container.yml --ref main -f publish=true

Docker publication is restricted to the main branch.

The Apptainer container has been built and scientifically tested
through stages 1–9 on HiPerGator. Docker delivery and automated
release publication are configured but have not yet been
validated through execution.

Routine CI does not require GPU resources, external scientific
model weights or access to HiPerGator.
