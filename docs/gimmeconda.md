# Gimme Conda

A Python utility that provisions a conda environment with Jupyter Lab for a project folder. Point it at a directory and it creates (or reuses) an environment, registers a kernel, writes launch helpers, and optionally opens Jupyter Lab.

Script: [`environment/gimmeconda.py`](../environment/gimmeconda.py)

## Overview

Starting a notebook-based analysis project usually means installing conda, picking packages, creating an environment, wiring a Jupyter kernel, and remembering how to launch it later. This script does that sequence in one command.

If conda is not on `PATH`, it can download and install Miniconda (after confirmation). If the target folder has no `environment.yml`, it can write a default one (when PyYAML is available) or fall back to a smaller package set.

## Features

- **Conda bootstrap**: Detects conda; offers to install Miniconda if missing
- **Project-scoped setup**: Creates the target folder if needed
- **Environment from YAML or defaults**: Uses existing `environment.yml`, generates a default file, or creates a minimal env
- **Optional pip extras**: Installs `requirements.txt` into the new env when that file exists
- **Jupyter kernel**: Registers a user kernel named after the environment
- **Local helpers**: Writes `.jupyter/jupyter_notebook_config.py` and a launch script (`launch_jupyter.bat` or `launch_jupyter.sh`)
- **Auto-launch**: Starts Jupyter Lab in the project folder unless `--no-launch` is set

## Prerequisites

- **Python 3.7+** to run the provisioner itself
- **Conda** (Anaconda or Miniconda) on `PATH`, or willingness to let the script install Miniconda
- **PyYAML** (optional): required only to write a default `environment.yml`. Without it, the script creates a minimal conda environment instead
- **Write access** to the project folder and (for kernel registration) your user Jupyter data directory
- **Network access** for conda package downloads and, if requested, the Miniconda installer

```bash
# Verify Python
python --version

# Verify conda (after install, a new terminal may be required)
conda --version
```

## Installation

No package install is required for the script. Run it with the Python interpreter you already have.

```bash
python environment/gimmeconda.py --help
```

To generate default `environment.yml` files, install PyYAML in the interpreter that runs the script:

```bash
pip install pyyaml
```

## Usage

### Basic usage

Provision the current directory (environment name defaults to `jupyter_<folder_name>`):

```bash
python environment/gimmeconda.py .
```

Provision a specific project folder (created if missing):

```bash
python environment/gimmeconda.py /path/to/my-project
```

Windows example:

```bash
python environment/gimmeconda.py C:\Users\YourName\Documents\my-analysis
```

### Custom environment name

```bash
python environment/gimmeconda.py ./ml-project --env-name analysis-env
```

### Minimal environment (faster)

Skips `environment.yml` and creates a smaller set of packages:

```bash
python environment/gimmeconda.py ./data-analysis --minimal
```

### Recreate an existing environment

Removes the named conda env and provisions again:

```bash
python environment/gimmeconda.py ./ml-project --force
```

Without `--force`, an existing environment is left in place. If launch is enabled, Jupyter Lab still starts.

### Create without opening Jupyter

```bash
python environment/gimmeconda.py ./research --no-launch
```

### Verbose logging

```bash
python environment/gimmeconda.py ./research --verbose
```

### Built-in help

```bash
python environment/gimmeconda.py --help
python environment/gimmeconda.py help
```

## Command Line Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `folder` | Path | Required | Project folder for the Jupyter environment |
| `--env-name` | String | `jupyter_<folder_name>` | Conda environment name |
| `--force` | Flag | False | Remove and recreate the environment if it already exists |
| `--minimal` | Flag | False | Create the minimal package set instead of using / generating `environment.yml` |
| `--no-launch` | Flag | False | Provision only; do not start Jupyter Lab |
| `--verbose` | Flag | False | Set logging to DEBUG |

The help epilog mentions `--dry-run`. That flag is **not implemented**; it is not parsed by the CLI.

## What Gets Created

After a successful provision, the project folder typically contains:

| Path | Purpose |
|------|---------|
| `environment.yml` | Written when the file was missing, `--minimal` was not used, and PyYAML is available |
| `.jupyter/jupyter_notebook_config.py` | Notebook dir set to the project folder; browser open; port `8888` |
| `launch_jupyter.bat` | Windows helper: `conda activate` then `jupyter lab` |
| `launch_jupyter.sh` | macOS/Linux helper (executable); same flow as the `.bat` file |

A Jupyter kernel is registered for the current user:

- Kernel name: the conda environment name
- Display name: `Python (<env_name>)`

Existing `requirements.txt` in the project folder is installed with `pip` inside the environment after conda create.

## Package Sets

### Default `environment.yml` (when generated)

Channels: `conda-forge`, `defaults`.

Conda packages:

- `python=3.11`
- `jupyter`, `notebook`, `jupyterlab`, `ipykernel`
- `numpy`, `pandas`, `matplotlib`, `seaborn`, `scikit-learn`
- `requests`, `pip`

Pip packages listed in that YAML:

- `ipywidgets`, `plotly`

### Minimal (`--minimal`, or no PyYAML and no existing YAML)

- `python=3.11`
- `jupyter`, `notebook`, `jupyterlab`, `ipykernel`
- `numpy`, `pandas`, `matplotlib`

## Provisioning Flow

1. Check that `conda` is available. If not, prompt to download and install Miniconda for the current OS/arch, then re-check.
2. Create the project folder if it does not exist.
3. If the environment already exists and `--force` is off, skip create; launch Jupyter if launch is enabled.
4. If `--force`, remove the existing environment with `conda env remove`.
5. Create the environment:
   - `--minimal` → `conda create` with the minimal package list
   - Else if `environment.yml` exists → `conda env create -f environment.yml`
   - Else try to write default YAML (needs PyYAML) and create from it; on `ImportError`, use the minimal create path
6. Install `requirements.txt` via `conda run -n <env> pip install -r ...` if the file exists
7. Register the ipykernel
8. Write Jupyter config and launch script
9. Start Jupyter Lab unless `--no-launch`

## Miniconda Install Behavior

When conda is missing, the script asks: `Would you like me to download and install Miniconda? (y/n)`.

| Platform | Installer | Notes |
|----------|-----------|--------|
| Windows x86_64 | `Miniconda3-latest-Windows-x86_64.exe` | Silent install: Just Me, add to PATH, do not register as system Python |
| Windows x86 | `Miniconda3-latest-Windows-x86.exe` | Same silent flags |
| macOS arm64 | `Miniconda3-latest-MacOSX-arm64.sh` | Batch install to `~/miniconda3` |
| macOS x86_64 | `Miniconda3-latest-MacOSX-x86_64.sh` | Same prefix |
| Linux x86_64 | `Miniconda3-latest-Linux-x86_64.sh` | Same prefix |

On Unix, `PATH` is updated for the **current process** to `~/miniconda3/bin`. A new terminal is often still required for later shells. If conda is still not found after install, the script exits and asks you to restart the terminal and run again.

Unsupported OS or non-x64 Linux is rejected with an error.

## Architecture

### `CondaEnvironmentError`

Raised for conda-related failures (create, missing conda after install, user declined install).

### `CondaProvisioner`

Holds `project_folder`, `env_name`, paths to `environment.yml` and `requirements.txt`.

**Methods:**

- `check_conda_available() -> bool`: Runs `conda --version`
- `install_miniconda() -> bool`: Download/install flow with user confirmation
- `environment_exists() -> bool`: Searches `conda env list` output for `env_name`
- `create_default_environment_yml() -> None`: Writes default YAML (imports `yaml`)
- `create_environment_from_yml() -> None`: `conda env create -f`
- `create_environment_minimal() -> None`: `conda create -n ... -c conda-forge ... -y`
- `install_requirements_txt() -> None`: Optional pip install; logs a warning on failure
- `register_jupyter_kernel() -> None`: `python -m ipykernel install --user`; warning on failure
- `create_notebook_config() -> None`: Writes `.jupyter/jupyter_notebook_config.py`
- `create_launch_script() -> Path`: Platform-specific launch helper
- `provision(force, minimal, launch) -> None`: Orchestrates the full flow
- `launch_jupyter() -> None`: `conda run -n <env> jupyter lab --notebook-dir <folder>`

### `main() -> None`

CLI entry: argparse, optional DEBUG logging, maps `--no-launch` to `launch=False`.

## Logging

Uses the standard `logging` module (`INFO` by default; `DEBUG` with `--verbose`):

```
%(asctime)s - %(levelname)s - %(message)s
```

## Safety and Side Effects

- **Miniconda**: Downloads from `repo.anaconda.com` and runs the official installer. Windows install is silent (`/S`) with PATH modification.
- **`--force`**: Deletes the conda environment of that name globally (not only files in the project folder).
- **Kernel install**: Writes under the user Jupyter kernels directory.
- **Existing YAML**: An existing `environment.yml` is used as-is; the `name:` field inside the file should match `--env-name` or conda may create a differently named env than the script expects for later `conda run -n` steps.
- **Kernel / pip failures**: Logged as warnings; provisioning may still continue.

## Limitations

1. **`--dry-run` is documented in the help text but not implemented**
2. **Environment existence check** is a substring match on `conda env list` output (similar names can collide)
3. **YAML `name` vs `--env-name`**: create-from-yml uses the name inside the file; later commands use `self.env_name`
4. **Launch scripts** use `conda activate`; that requires conda’s shell hook to be initialized in that shell
5. **Jupyter config** sets classic `NotebookApp` options; Jupyter Lab still launches from the CLI with `--notebook-dir`
6. **32-bit Linux** is not supported for auto Miniconda install
7. **No rollback** if create succeeds but a later step fails

## Use Cases

### New analysis folder

```bash
python environment/gimmeconda.py ./quarterly-report
```

### Existing project with `environment.yml`

Place YAML in the folder first, then:

```bash
python environment/gimmeconda.py ./ml-project --no-launch
```

### Extra pip packages

Add `requirements.txt` next to the project, then provision as usual. Those packages are installed after the conda env exists.

### Re-open notebooks later

Use the generated launch script, or:

```bash
conda activate jupyter_my-project
jupyter lab --notebook-dir "/path/to/my-project"
```

## Troubleshooting

| Symptom | What to try |
|---------|-------------|
| `Conda is not available` | Install Miniconda when prompted, or install from [Miniconda docs](https://docs.conda.io/en/latest/miniconda.html), then open a new terminal |
| Conda installed but still not found | Restart the terminal so PATH updates; rerun the script |
| `PyYAML not available, creating minimal environment` | `pip install pyyaml` and rerun without `--minimal` if you want the default YAML |
| Kernel missing in Jupyter | Check logs for kernel registration warnings; run `python -m ipykernel install --user` inside the env |
| Jupyter does not start | Provision with `--verbose`; confirm the env exists: `conda env list` |
| Wrong packages | Edit `environment.yml`, then `--force` (destroys the old env) |

## Related Tools

- [Miniconda](https://docs.conda.io/en/latest/miniconda.html): Lightweight conda installer
- [conda env](https://docs.conda.io/projects/conda/en/latest/user-guide/tasks/manage-environments.html): Environment create/update from YAML
- [ipykernel](https://ipython.readthedocs.io/en/stable/install/kernel_install.html): Jupyter kernel registration

## License

MIT License — see the repository `LICENSE` file.
