#!/bin/bash
{{header}}
{{directives}}

set -euo pipefail

echo "Job ${SLURM_JOB_ID:-unknown} (${SLURM_JOB_NAME:-unnamed}) on $(hostname) started $(date)"

{{environment}}

{{launch}}

echo "Job ${SLURM_JOB_ID:-unknown} finished $(date)"
