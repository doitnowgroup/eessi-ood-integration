#!/bin/bash
export SINGULARITY_TMPDIR=$HOME/singularity-tmp
sudo -E singularity build ~/images/xfce-rocky9_6.sif ./Singularity-rocky9.6-xfce
mkdir -p /ondemand/images/
cp ~/images/xfce-rocky9_6.sif /ondemand/images/
