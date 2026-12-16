#!/bin/bash
mkdir -p /ondemand/singularity-tmp
export SINGULARITY_TMPDIR=/ondemand/singularity-tmp
singularity pull /ondemand/images/ood-jupyter.sif docker://quay.io/jupyter/datascience-notebook:2026-07-28
singularity pull /ondemand/images/ood-rstudio.sif docker://rocker/tidyverse:4.3.1
