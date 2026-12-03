#!/usr/bin/env python
"""Fit the canonical HNN ERP drives to an experimental ERP using CMA-ES.

Uses ``hnn_core.optimization.Optimizer`` with ``solver="cma"``. Each CMA-ES
generation simulates ``popsize`` parameter sets in parallel via
``BatchSimulate`` (joblib/loky backend, ``n_jobs=n_procs``), so this script is
launched with plain ``python`` (not ``mpiexec``); see ``opt_ERP_cma.sh``.

hnn-core writes a checkpoint (``cma_checkpoint.pkl``) to the output directory
every 10 generations. Passing ``--continue_checkpoint`` resumes the CMA-ES run
from that checkpoint, since hnn-core itself has no resume option.
"""

import os
import os.path as op
import pickle
import urllib.request

import matplotlib

matplotlib.use("Agg")  # headless (cluster) plotting
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from hnn_core import neymotin_2020_model, read_dipole, simulate_dipole  # noqa: E402
from hnn_core.dipole import average_dipoles  # noqa: E402
from hnn_core.optimization import (  # noqa: E402
    Optimizer,
    _update_params,
    generate_opt_history_table,
)

TARGET_URL = (
    "https://raw.githubusercontent.com/jonescompneurolab/hnn/master/data/"
    "MEG_detection_data/S1_SupraT.txt"
)
CHECKPOINT_FNAME = "cma_checkpoint.pkl"

# ---------------------------------------------------------------------------
# ERP drives to optimize. The initial values are the canonical ERP drives of
# ``neymotin_2020_model(add_erp_drives=True)``; each entry is
# (initial_value, (lower_bound, upper_bound)).
# ---------------------------------------------------------------------------
DRIVE_PARAMS = {
    "evprox1": {
        "mu": (26.61, (10.0, 45.0)),
        "sigma": (2.47, (1.0, 10.0)),
        "ampa": {
            "L2_basket": (0.08831, (0.0, 0.3)),
            "L2_pyramidal": (0.01525, (0.0, 0.1)),
            "L5_basket": (0.19934, (0.0, 0.6)),
            "L5_pyramidal": (0.00865, (0.0, 0.05)),
        },
        "nmda": {},
    },
    "evdist1": {
        "mu": (63.53, (45.0, 85.0)),
        "sigma": (3.85, (1.0, 15.0)),
        "ampa": {
            "L2_basket": (0.006562, (0.0, 0.05)),
            "L2_pyramidal": (7e-6, (0.0, 0.01)),
            "L5_pyramidal": (0.142300, (0.0, 0.5)),
        },
        "nmda": {
            "L2_basket": (0.019482, (0.0, 0.1)),
            "L2_pyramidal": (0.004317, (0.0, 0.05)),
            "L5_pyramidal": (0.080074, (0.0, 0.3)),
        },
    },
    "evprox2": {
        "mu": (137.12, (110.0, 165.0)),
        "sigma": (8.33, (2.0, 20.0)),
        "ampa": {
            "L2_basket": (3e-6, (0.0, 0.01)),
            "L2_pyramidal": (1.438840, (0.0, 3.0)),
            "L5_basket": (0.008958, (0.0, 0.05)),
            "L5_pyramidal": (0.684013, (0.0, 2.0)),
        },
        "nmda": {},
    },
}

# Fixed (not optimized) drive settings, matching neymotin_2020_model
DRIVE_FIXED = {
    "evprox1": {"location": "proximal", "event_seed": 507},
    "evdist1": {"location": "distal", "event_seed": 272},
    "evprox2": {"location": "proximal", "event_seed": 777},
}
SYN_DELAYS = {
    "proximal": {
        "L2_basket": 0.1,
        "L2_pyramidal": 0.1,
        "L5_basket": 1.0,
        "L5_pyramidal": 1.0,
    },
    "distal": {"L2_basket": 0.1, "L2_pyramidal": 0.1, "L5_pyramidal": 0.1},
}


def _flatten_drive_params():
    """Turn DRIVE_PARAMS into flat ``initial_params`` and ``constraints`` dicts.

    Parameter names look like ``evprox1_mu`` or ``evdist1_nmda_L5_pyramidal``.
    """
    initial_params, constraints = dict(), dict()
    for drive_name, spec in DRIVE_PARAMS.items():
        for key in ("mu", "sigma"):
            init, bounds = spec[key]
            initial_params[f"{drive_name}_{key}"] = float(init)
            constraints[f"{drive_name}_{key}"] = bounds
        for receptor in ("ampa", "nmda"):
            for cell_type, (init, bounds) in spec[receptor].items():
                name = f"{drive_name}_{receptor}_{cell_type}"
                initial_params[name] = float(init)
                constraints[name] = bounds
    return initial_params, constraints


def set_params(net, params):
    """Add the ERP evoked drives to ``net`` using the values in ``params``.

    Called by hnn-core as ``set_params(net, params)`` on a fresh copy of the
    drive-less network for every simulation.
    """
    for drive_name, spec in DRIVE_PARAMS.items():
        location = DRIVE_FIXED[drive_name]["location"]
        weights = {
            receptor: {
                cell_type: params[f"{drive_name}_{receptor}_{cell_type}"]
                for cell_type in spec[receptor]
            }
            or None
            for receptor in ("ampa", "nmda")
        }
        net.add_evoked_drive(
            drive_name,
            mu=params[f"{drive_name}_mu"],
            sigma=params[f"{drive_name}_sigma"],
            numspikes=1,
            location=location,
            weights_ampa=weights["ampa"],
            weights_nmda=weights["nmda"],
            synaptic_delays=SYN_DELAYS[location],
            event_seed=DRIVE_FIXED[drive_name]["event_seed"],
        )


def _load_target(target_fname):
    """Load the experimental ERP, downloading S1_SupraT.txt if it is missing."""
    if not op.exists(target_fname):
        print(f"{target_fname} not found; downloading from {TARGET_URL}")
        urllib.request.urlretrieve(TARGET_URL, target_fname)
    return read_dipole(target_fname)


def _resume_cma(optim, checkpoint_fname, max_iter, obj_fun_kwargs):
    """Continue a CMA-ES run from an hnn-core checkpoint.

    Mirrors the ask/tell loop of ``hnn_core.optimization.general_optimization.
    _run_opt_cma``, and fills in ``optim.net_``, ``optim.obj_`` and
    ``optim.opt_params_`` just like ``Optimizer.fit`` does.
    """
    with open(checkpoint_fname, "rb") as f:
        checkpoint = pickle.load(f)
    es = checkpoint["es"]
    obj_values = checkpoint["obj_values"]
    print(f"Resuming CMA-ES from {checkpoint_fname} at generation {es.countiter}")

    # allow raising the iteration budget relative to the original run
    es.opts.set({"maxiter": max_iter})
    optim.max_iter = max_iter

    def _obj_func(predicted_params):
        return optim.obj_fun(
            initial_net=optim._initial_net,
            initial_params=optim.initial_params,
            set_params=optim._set_params,
            predicted_params=predicted_params,
            update_params=_update_params,
            obj_values=obj_values,
            tstop=optim.tstop,
            obj_fun_kwargs=obj_fun_kwargs,
        )

    backup_dir = obj_fun_kwargs["pth_backup"]
    while not es.stop():
        solutions = es.ask()
        es.tell(solutions, _obj_func(solutions))
        es.disp()
        if es.countiter % 10 == 0:
            with open(op.join(backup_dir, CHECKPOINT_FNAME), "wb") as f:
                pickle.dump({"es": es, "obj_values": obj_values}, f)
    es.result_pretty()

    best_params = es.result.xbest
    net_ = optim._initial_net.copy()
    set_params(net_, _update_params(optim.initial_params, best_params))

    optim.net_ = net_
    optim.obj_ = [np.min(obj_values[:idx]) for idx in range(1, max_iter + 1)]
    optim.opt_params_ = best_params


def _save_results(optim, target, obj_fun_kwargs, target_fname, output_dir):
    """Write the optimized parameters, a text report, and diagnostic plots."""
    opt_params = dict(_update_params(optim.initial_params, optim.opt_params_))
    with open(op.join(output_dir, "opt_params.pkl"), "wb") as f:
        pickle.dump(
            {
                "opt_params": opt_params,
                "initial_params": optim.initial_params,
                "constraints": optim.constraints,
                "obj": optim.obj_,
                "obj_fun_kwargs": {
                    k: v for k, v in obj_fun_kwargs.items() if k != "target"
                },
            },
            f,
        )

    report = generate_opt_history_table(
        [
            {
                "initial_params": optim.initial_params,
                "opt_params": list(optim.opt_params_),
                "obj_values": optim.obj_,
                "solver": optim.solver,
                "obj_fun": optim.obj_fun_name,
                "max_iter": optim.max_iter,
                "target_data": op.basename(target_fname),
                "n_trials": obj_fun_kwargs["n_trials"],
            }
        ],
        report_timestamp=np.datetime64("now").astype(str),
    )
    with open(op.join(output_dir, "opt_report.txt"), "w") as f:
        f.write(report)
    print(report)

    fig = optim.plot_convergence(show=False)
    fig.savefig(op.join(output_dir, "convergence.png"), dpi=150)
    plt.close(fig)

    # Re-simulate the best parameters, preprocessed the same way as during
    # the optimization, and compare to the target.
    dpls = simulate_dipole(
        optim.net_,
        tstop=optim.tstop,
        dt=obj_fun_kwargs["dt"],
        n_trials=obj_fun_kwargs["n_trials"],
    )
    for dpl in dpls:
        dpl.scale(obj_fun_kwargs["scale_factor"])
        dpl.smooth(obj_fun_kwargs["smooth_window_len"])
    best_dpl = average_dipoles(dpls)
    best_dpl.write(op.join(output_dir, "opt_dipole.txt"))

    fig, ax = plt.subplots(figsize=(8, 4), constrained_layout=True)
    target.plot(ax=ax, layer="agg", show=False, color="black")
    best_dpl.plot(ax=ax, layer="agg", show=False, color="tab:red")
    ax.legend(["target", "optimized"])
    ax.set_title("CMA-ES ERP fit")
    fig.savefig(op.join(output_dir, "opt_dipole.png"), dpi=150)
    plt.close(fig)


def opt_cma(
    max_iter=1,
    popsize=1,
    n_procs=20,
    scaling_factor=1000,
    smooth_win=5,
    continue_checkpoint=False,
    target_fname="S1_SupraT.txt",
    output_dir="opt_cma_results",
    n_trials=1,
    dt=0.025,
    sigma0=0.25,
    tolfun=0.01,
    seed=123,
):
    """Optimize the ERP drives of the Neymotin 2020 model with CMA-ES.

    Parameters
    ----------
    max_iter : int
        Maximum number of CMA-ES generations.
    popsize : int
        Number of parameter sets simulated per generation.
    n_procs : int
        Number of parallel jobs (``n_jobs``) used to simulate each generation.
    scaling_factor : float
        Dipole scale factor applied to each simulation before comparison.
    smooth_win : float
        Smoothing window length (ms) applied to each simulation before
        comparison.
    continue_checkpoint : bool
        If True, resume from ``<output_dir>/cma_checkpoint.pkl``.
    target_fname : str
        Experimental ERP to fit (two-column text file: time, dipole).
    output_dir : str
        Where checkpoints and results are written.
    n_trials : int
        Number of trials simulated and averaged per parameter set.
    dt : float
        Integration time step (ms).
    sigma0 : float
        Initial CMA-ES step size, as a fraction of each parameter's range.
    tolfun : float
        CMA-ES objective-function tolerance stopping criterion.
    seed : int
        Seed for the CMA-ES random number generator.

    Returns
    -------
    optim : instance of Optimizer
        The fitted optimizer (``optim.net_`` holds the optimized network).
    """
    os.makedirs(output_dir, exist_ok=True)

    target = _load_target(target_fname)
    tstop = float(target.times[-1])

    # Drive-less network; ``set_params`` adds the ERP drives on each copy.
    net = neymotin_2020_model()
    initial_params, constraints = _flatten_drive_params()

    optim = Optimizer(
        net,
        tstop=tstop,
        constraints=constraints,
        set_params=set_params,
        initial_params=initial_params,
        solver="cma",
        obj_fun="dipole_rmse",
        max_iter=max_iter,
    )

    obj_fun_kwargs = dict(
        target=target,
        n_trials=n_trials,
        dt=dt,
        scale_factor=scaling_factor,
        smooth_window_len=smooth_win,
        popsize=popsize,
        n_jobs=n_procs,
        sigma0=sigma0,
        tolfun=tolfun,
        seed=seed,
        pth_backup=output_dir,
        verbose=False,
    )

    checkpoint_fname = op.join(output_dir, CHECKPOINT_FNAME)
    if continue_checkpoint:
        if not op.exists(checkpoint_fname):
            raise FileNotFoundError(
                f"--continue_checkpoint was set, but {checkpoint_fname} does not exist"
            )
        _resume_cma(optim, checkpoint_fname, max_iter, obj_fun_kwargs)
    else:
        print(
            f"Optimizing {len(constraints)} parameters with CMA-ES "
            f"(max_iter={max_iter}, popsize={popsize}, n_jobs={n_procs})"
        )
        optim.fit(**obj_fun_kwargs)

    _save_results(optim, target, obj_fun_kwargs, target_fname, output_dir)
    return optim


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Run the optimization pipeline.')
    parser.add_argument('--max_iter', type=int, default=1,
                        help='Maximum iterations')
    parser.add_argument('--popsize', type=int, default=1,
                        help='Population size')
    parser.add_argument('--n_procs', type=int, default=20,
                        help='Number of processors to use with MPI')
    parser.add_argument('--scale_factor', type=int, default=1000,
                        help='scale factor for dipole')
    parser.add_argument('--smooth_window_len', type=int, default=5,
                        help='scale factor for dipole')
    parser.add_argument('--continue_checkpoint', action='store_true',
                        help='continue from checkpoint?')
    args = parser.parse_args()

    opt_cma(max_iter=args.max_iter,
                popsize=args.popsize,
                n_procs=args.n_procs,
                scaling_factor=args.scale_factor,
                smooth_win=args.smooth_window_len,
                continue_checkpoint=args.continue_checkpoint)
