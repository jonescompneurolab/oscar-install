#!/bin/bash
#SBATCH -J opt_cma
#SBATCH -t 48:00:00
#SBATCH --mem=180G
#SBATCH --ntasks=63
#SBATCH --exclude=node2430,node2414,node2428,node2418,node2416,node1940

# Specify an output file
#SBATCH -o opt_cma-%j.out
# also write errors to output
#SBATCH -e opt_cma-%j.out

# Runs Step 2 of the ERP pipeline: CMA-ES optimization of the evoked-drive
# parameters (step2_optimize_ERP_cma.py, by Katharina Duecker). Submit from the
# directory containing that script with:
#     sbatch step2_optimize_ERP_cma.sh

# Batch jobs don't read ~/.bashrc, so apply the README's file-limit setting here
ulimit -l unlimited

# Activate the default HNN-Core uv environment from the README (Step 8)
source ~/hnn-core/.venv/bin/activate
which python               # just double checking if we're in the right place

# This script parallelizes with joblib (not MPI), so no MPI module is needed and
# it is launched with plain `python`, not `mpiexec`.
python step2_optimize_ERP_cma.py --max_iter 200 --popsize 200 --n_procs 50 --scale_factor 1000 --smooth_window_len 5

# stats file
scontrol show job $SLURM_JOB_ID >> ${SLURM_JOB_NAME}-${SLURM_JOB_ID}.stats
sacct -j $SLURM_JOB_ID --format=JobID,JobName,MaxRSS,Elapsed >> ${SLURM_JOB_NAME}-${SLURM_JOB_ID}.stats
