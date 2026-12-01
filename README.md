# oscar-install

For any students/researchers who need to use HNN-Core on Brown's Oscar supercomputing environment, this repository should have everything they need to get started.

As of 2026-12-01, this guide has been rewritten to no longer use Anaconda / `conda` and instead use the much more user-friendly [`uv` Python package version and environment manager](https://docs.astral.sh/uv/). `uv` is not only supported on OSCAR but in fact most of CCV has already transitioned to using `uv` instead of `conda`. **If you are reading this after 2026-12-01 and therefore after the HNN-Core v1.0.0 update, it is recommended that you follow the new instructions to reinstall HNN-Core on OSCAR**. The instructions, and the setup/scripts, are *much* simpler than they were before!

If you run into any issues with this guide or don't understand something, please reach out to Austin!

# Step 0: Register for an Oscar account

First, go to this page on our lab's Notion to find out how to sign up for an Oscar account: <https://www.notion.so/jonescompneurolab/Oscar-Guide-651fd55a117a41fc998b7c9a62f302b2> .

# Step 1: Connect to Oscar

All the below commands should be run from the "command line" using Oscar, not on your local computer. The easiest way to connect is either through an SSH session ([Oscar instructions here](https://docs.ccv.brown.edu/oscar/connecting-to-oscar/ssh)) or going to [Oscar's "OpenOnDemand" portal here](https://ood.ccv.brown.edu/pun/sys/dashboard) and launching a "Desktop" session. If you do a Desktop session, you can click the "Terminal Emulator" program at the bottom of the screen to start a terminal; that's where you should enter the commands. See [this guide](https://docs.ccv.brown.edu/oscar/connecting-to-oscar/open-ondemand/desktop-app-vnc) for more details on using the "Desktop" app, including how to enable copying and pasting (you have to click the tab on the left side of the screen, paste from your local computer into the window, and then paste again inside the OoD Desktop. It's kind of annoying.)

# Step 2: Setup your Github config on Oscar

Oscar prefers that you interact with Github through SSH authentication, which requires a little bit of setup.

First, follow the "Git Configuration" setup of <https://docs.ccv.brown.edu/oscar/managing-files/version-control#git-configuration> and run the following commands, **making sure to change them to use your Github account's email**. If you don't have a Github account, make one, and use the corresponding email here:

```
git config --global user.name "Jane Smith“
git config --global user.email jane@example.com
```

Next, create an SSH key using the instructions at <https://docs.github.com/en/authentication/connecting-to-github-with-ssh/generating-a-new-ssh-key-and-adding-it-to-the-ssh-agent?platform=linux> . Use your Github email. Continuing our example above, you can do this by the following command:

```
ssh-keygen -t ed25519 -C "jane@example.com"
```

Make sure you use a passphrase, and make sure to write it down. When you run future git commands that interact with Github (such as `git clone` or `git pull`), you will need to provide your passphrase.

Once you have created your new SSH key, you need to add the *public* part of the key to Github using the Github website. The instructions can be found here: <https://docs.github.com/en/authentication/connecting-to-github-with-ssh/adding-a-new-ssh-key-to-your-github-account>. Essentially, you need to copy the text inside the file `~/.ssh/id_ed25519.pub` from your Oscar account into a "New SSH key" tied to your Github account. The "public" part of your key is in the file that ends in `.pub` e.g. `~/.ssh/id_ed25519.pub`, while the "private" part of your key is the file that has the same name except it does not have a `.pub` file extension, e.g. `~/.ssh/id_ed25519`. You should upload the "public" part of your key, but not the "private" part.

# Step 3: Uninstall local hidden installations

You can skip this step if you already know what you're doing, in which case do the remaining steps in a *new* environment.

Before we create the HNN environment, we need to make sure you *don't* have a certain folder available. Sometimes, especially if you already have pre-existing Python environments, the presence of this folder causes issues later when we install our HNN environments.

Move into your home directory, and rename the `.local` to a different name. You can do this using the following:

```bash
cd ~
mv .local dot-local-backup
```

However, if **you already have existing Python virtual environments** that you need to keep and use, this step may cause them to stop working!

# (Optional) Step 4: Clean your conda environments

We will be switching from Anaconda / `conda` to `uv`, so if possible, it is recommended (but not required) that you remove your `conda` configuration and environments on OSCAR. If are new to OSCAR or just unsure, then you can skip this step.

1. Run the following command to enable `conda` commands:

```
module load miniforge3
```

2. You can see your list of installed Conda environments using

```
conda env list
```

3. If you have any existing HNN conda environments from previous installations, you should delete them using the following:

```
conda env remove -n <name>
```

For example, if you have previously been using the Conda environment named `hnn-core-conda-env`, then you should delete this by running the following

```
conda env remove -n hnn-core-conda-env
```

This will take a few minutes.

4. Finally, Use the "Text Editor" program to open the file at `~/.bashrc` (and `~/.zshrc` depending on your default shell) and remove any lines that automatically load `conda`. If you don't have any files by those names then continue on.

# Step 5: Change file limit

1. Open the files in your Home directory using the file explorer.

2. Go to "View" and make sure "Show Hidden Files" is checked.

3. Open the file `.bashrc` (note that it starts with a dot). If you don't have a file by that name, then create one (make sure to include the dot!).

4. Add the following line to the bottom of that file:

```
ulimit -l unlimited
```

You can now close the file and the file explorer.

# Step 6: Download `hnn-core` source code

Next, we want to "clone" or download the Git repository that contains all the code for HNN-Core. Run the following command:

```bash
cd ~
git clone git@github.com:jonescompneurolab/hnn-core
```

This will download the code into a new directory located `~/hnn-core` if it doesn't exist already. You will probably be asked for your SSH key passphrase that you entered previously. The rest of this guide **assumes** your HNN-Core source code is located at `~/hnn-core`; you should change the commands and scripts appropriately if you have it at a different location!

Note that if you are working with a colleague, and that colleague needs you to use a custom "branch", "fork", or version of HNN-Core, then you will need to follow additional directions from that colleague (ask Austin for help if you're unsure!!!).

If you already have a directory at `~/hnn-core`, then it is assumed you either know what you're doing, or that that directory is a copy of the HNN-Core source code. If so, then you should run the following commands in order to update your code: `cd ~/hnn-core ; git pull origin`. Again, if you run into problems, contact Austin!

# Step 7: Download and install `uv`

Next, instead of using Anaconda / `conda`, we're going to download the much easier to use `uv`. First, make sure that we are NOT in a `conda` environment using:

```bash
conda deactivate ; conda deactivate
```

If you get `conda: command not found... Install package 'conda' to provide command 'Copy'?` then hit N for NO.

Next, paste the following:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

# Step 8: Create, Install, and Test HNN-Core `uv` Python environment

Next, copy and paste the following. This will use `uv` to download Python 3.12, enter `~/hnn-core`, create a Python 3.12 environment *inside that directory* (located at `~/hnn-core/.venv`), install the local version of HNN-Core's source code, then run a test simulation to make sure that the code is installed correctly:

```bash
uv python install 3.12
cd ~/hnn-core
uv venv -p 3.12
source .venv/bin/activate
hash -r
uv pip install --editable ".[dev]"
python -c "
from hnn_core import neymotin_2020_model, MPIBackend, simulate_dipole
with MPIBackend(n_procs=2):
    simulate_dipole(neymotin_2020_model(), tstop=20)
print('--> SUCCESS: The test worked')"
```

This will create a new environment at `~/hnn-core/.venv`. Every time time you start up a new OpenOnDemand Desktop **or a new Interactive job**, and want to execute some Python code using HNN-Core or run the GUI, you will need to run the following command once in your Terminal window:

```bash
source ~/hnn-core/.venv/bin/activate
```

Afterwards, if you ever want to instead use a *different* Python virtual environment elsewhere, then you should either open a new Terminal window or "de-activate" this environment using:

```bash
deactivate
```

That *should* be it! Austin is still in the process of testing, but is potentially all the commands you will strictly need to run HNN-Core on OSCAR (v1.0.0 or later).

Note that `uv` and `venv` environments are *located in a directory* unlike `conda` environments, which are system wide. Ergo, you must use an activate script located in a particular location to activate `uv` environments (e.g. the script at `~/hnn-core/.venv/bin/activate`).

# Step 9: Using the environment(s)

This section is a work in progress.

**Warning**: From the Oscar [OpenOnDemand portal](https://ood.ccv.brown.edu/pun/sys/dashboard/), do NOT use the Desktop session setting for "6 Cores, 15GB Memory, 4 days". Other settings appear fine, but there is something wrong with that setting that prevents HNN-Core from using all the cores available.

### HNN-Core GUI

To use the the **HNN-Core GUI on Oscar** ([see example GUI tutorial here](https://dylansdaniels.github.io/website_redesign/content/05_erps/erps_in_gui.html)), the only current method is:

- Start an Oscar "Desktop" [OpenOnDemand session](https://ood.ccv.brown.edu/pun/sys/dashboard/) (anything except the "6 Cores" setting).
- Open the Terminal Emulator application like above.
- Re-activate your created environment from above.
- Run the command `hnn-gui`.
- The GUI should then open in the browser inside your Desktop session after a few seconds.
- If you are using the GUI, you can increase the "Cores" setting to `N-1` where `N` is the number of Cores you requested. This will greatly speed up your simulations.

### Jupyter

There are many ways to use Jupyter notebooks, all of which require running a server. Oscar's documentation provides guidance on several [ways to run Jupyter here](https://docs.ccv.brown.edu/oscar/jupyter-notebooks/jupyter-notebooks-on-oscar-1), some of which are difficult.

The easiest way to run Jupyter from inside either of our environments is the following:

- Start an Oscar "Desktop" [OpenOnDemand session](https://ood.ccv.brown.edu/pun/sys/dashboard/) (anything except the "6 Cores" setting).
- Open the Terminal Emulator application like above.
- Re-activate your created environment from above.
- Run the command `jupyter lab`.
- The Jupyter Lab interface should then open in the browser inside your Desktop session after a few seconds. Get sciencing!
- If you need to stop the server, you can go to the Terminal Emulator window, then press "Control + c" twice.

If the latency (lag) of the Desktop app is too much for you, then you may get better results by changing the "Compression" and "Image Quality" sliders for the Desktop app, depending on your connection speed. If it is still too slow for your preference, then try using the "Using a Batch Job" or "In an Interactive Session" sections of [Oscar's Jupyter docs here](https://docs.ccv.brown.edu/oscar/jupyter-notebooks/jupyter-notebooks-on-oscar-1). However, you will have to modify the instructions with the appropriate lines from the `oscar-install/activate-<environment>.sh` file that you use above. Ask Austin for help if you want to set this up, it's not intuitive.

Unfortunately, the "Basic Jupyter Notebook with Anaconda" and "Jupyter Notebook for Python Environemnts" apps from [Oscar OpenOnDemand](https://ood.ccv.brown.edu/pun/sys/dashboard/) do *not* appear to work with our environments. This is currently being investigated.

# (Optional) Step 10: Use OSCAR-specific modules

TODO test slurm submission etc.

Austin is still testing these additional steps, but it may be possible to have your simulations run slightly faster (unclear how much) by replacing our use of `pip`'s `openmpi` package with OSCAR's custom-compiled modules of MPI. If you want to try this "experimental" feature, then enter your environment and uninstall the `pip` `openmpi` package using the following:

```bash
cd ~/hnn-core
source .venv/bin/activate
uv pip uninstall openmpi
```

Then load the latest MPI module using the following command:

```bash
module load hpcx-mpi/2.25.1s-le4f
```

NOTE: Depending on when you are reading this, there may be newer versions of this or a similar MPI module that you can use instead. You can browse available MPI modules using `module spider mpi`

If you then run the "test simulation" command, it should work, but *using the new module* instead of the default `openmpi` install:

```bash
python -c "
from hnn_core import neymotin_2020_model, MPIBackend, simulate_dipole
with MPIBackend(n_procs=2):
    simulate_dipole(neymotin_2020_model(), tstop=20)
print('--> SUCCESS: The test worked')"
```

If you want to load modules and activate your environment all in one go, then you can create such a script using:

```bash
echo $'source ~/hnn-core/.venv/bin/activate\nmodule load hpcx-mpi/2.25.1s-le4f' > ~/source-activate-venv-modules.sh
```

This will create a script at `~/source-activate-venv-modules.sh` which you can run using

```bash
source ~/source-activate-venv-modules.sh
```

anytime that you want to both load the modules and the Python environment.

# Deprecations

If you want to view the old version of the scripts that still used `conda` etc., then click here: <https://github.com/jonescompneurolab/oscar-install/tree/guide-2.0>
