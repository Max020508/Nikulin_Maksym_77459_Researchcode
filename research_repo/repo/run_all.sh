#!/bin/sh
# Reproduces all measurements. Runs sequentially (1 vCPU). Output: data/*.csv
set -e
make
./bench meta > data/meta.csv
./bench e3 > data/e3_branch.csv
./bench e2b > data/e2b_padding.csv
./bench e2 > data/e2_matrix.csv
./bench e1 small > data/e1a_small_pages.csv
./bench e1 huge > data/e1b_huge_pages.csv
echo ALL DONE > data/done.flag
