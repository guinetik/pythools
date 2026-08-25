#!/usr/bin/env python3
"""
Conda Environment Provisioner for Jupyter Notebooks

Creates a conda environment with Jupyter notebook support in a specified project folder.
Automatically sets up kernels, installs common data science packages, and launches Jupyter.
"""

import argparse
import json
import subprocess
import sys
import os
import urllib.request
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import logging
import shutil
import platform

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CondaEnvironmentError(Exception):
    """Custom exception for conda environment operations"""
    pass


class CondaProvisioner:
    """
    Conda environment provisioner with Jupyter notebook integration.
    """

    def __init__(self, project_folder: Path, env_name: Optional[str] = None):
        self.project_folder = Path(project_folder).resolve()
        self.env_name = env_name or f"jupyter_{self.project_folder.name}"
        self.env_file = self.project_folder / "environment.yml"
        self.requirements_file = self.project_folder / "requirements.txt"

    def check_conda_available(self) -> bool:
        """Check if conda is available in the system"""
        try:
            result = subprocess.run(
                ["conda", "--version"],
                capture_output=True,
                text=True,
                check=True
            )
            logger.info(f"Found conda: {result.stdout.strip()}")
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

    def install_miniconda(self) -> bool:
        """Download and install Miniconda automatically"""
        logger.info("🚀 Conda not found. Let me install Miniconda for you...")

        # Get platform-specific installer URL
        system = platform.system().lower()
        machine = platform.machine().lower()

        if system == "windows":
            if "64" in machine or "amd64" in machine:
                url = "https://repo.anaconda.com/miniconda/Miniconda3-latest-Windows-x86_64.exe"
                installer_name = "Miniconda3-latest-Windows-x86_64.exe"
            else:
                url = "https://repo.anaconda.com/miniconda/Miniconda3-latest-Windows-x86.exe"
                installer_name = "Miniconda3-latest-Windows-x86.exe"
        elif system == "darwin":  # macOS
            if "arm64" in machine or "m1" in machine.lower():
                url = "https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-arm64.sh"
                installer_name = "Miniconda3-latest-MacOSX-arm64.sh"
            else:
                url = "https://repo.anaconda.com/miniconda/Miniconda3-latest-MacOSX-x86_64.sh"
                installer_name = "Miniconda3-latest-MacOSX-x86_64.sh"
        elif system == "linux":
            if "64" in machine or "amd64" in machine:
                url = "https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh"
                installer_name = "Miniconda3-latest-Linux-x86_64.sh"
            else:
                logger.error("❌ Unsupported Linux architecture")
                return False
        else:
            logger.error(f"❌ Unsupported operating system: {system}")
            return False

        try:
            # Ask user for confirmation
            response = input(f"\n🤖 Would you like me to download and install Miniconda? (y/n): ").strip().lower()
            if response not in ['y', 'yes']:
                logger.info("❌ Installation cancelled by user")
                return False

            # Download installer
            temp_dir = tempfile.mkdtemp()
            installer_path = Path(temp_dir) / installer_name

            logger.info(f"📥 Downloading Miniconda from {url}...")
            logger.info("⏳ This may take a few minutes depending on your internet speed...")

            urllib.request.urlretrieve(url, installer_path)
            logger.info(f"✅ Downloaded to {installer_path}")

            # Run installer
            if system == "windows":
                logger.info("🔧 Running Windows installer...")
                logger.info("⚠️  Please follow the installer prompts. Choose 'Add to PATH' when asked!")

                subprocess.run([
                    str(installer_path),
                    "/InstallationType=JustMe",
                    "/AddToPath=1",
                    "/RegisterPython=0",
                    "/S"  # Silent install
                ], check=True)

            else:  # macOS/Linux
                logger.info("🔧 Running installer...")
                subprocess.run([
                    "bash", str(installer_path), "-b", "-p",
                    str(Path.home() / "miniconda3")
                ], check=True)

                # Add to PATH for current session
                conda_path = Path.home() / "miniconda3" / "bin"
                current_path = os.environ.get("PATH", "")
                os.environ["PATH"] = f"{conda_path}:{current_path}"

            # Cleanup
            shutil.rmtree(temp_dir)

            logger.info("✅ Miniconda installation completed!")
            logger.info("🔄 You may need to restart your terminal for conda to be available")

            return True

        except Exception as e:
            logger.error(f"❌ Failed to install Miniconda: {e}")
            logger.info("💡 You can manually install from: https://docs.conda.io/en/latest/miniconda.html")
            return False

    def environment_exists(self) -> bool:
        """Check if the conda environment already exists"""
        try:
            result = subprocess.run(
                ["conda", "env", "list"],
                capture_output=True,
                text=True,
                check=True
            )
            return self.env_name in result.stdout
        except subprocess.CalledProcessError:
            return False

    def create_default_environment_yml(self) -> None:
        """Create a default environment.yml file if none exists"""
        default_env = {
            "name": self.env_name,
            "channels": ["conda-forge", "defaults"],
            "dependencies": [
                "python=3.11",
                "jupyter",
                "notebook",
                "jupyterlab",
                "ipykernel",
                "numpy",
                "pandas",
                "matplotlib",
                "seaborn",
                "scikit-learn",
                "requests",
                "pip",
                {
                    "pip": [
                        "ipywidgets",
                        "plotly"
                    ]
                }
            ]
        }

        with open(self.env_file, 'w') as f:
            import yaml
            yaml.dump(default_env, f, default_flow_style=False, sort_keys=False)

        logger.info(f"Created default environment.yml at {self.env_file}")

    def create_environment_from_yml(self) -> None:
        """Create conda environment from environment.yml"""
        logger.info(f"Creating conda environment '{self.env_name}' from {self.env_file}")

        try:
            subprocess.run(
                ["conda", "env", "create", "-f", str(self.env_file)],
                check=True,
                cwd=self.project_folder
            )
            logger.info(f"Successfully created environment '{self.env_name}'")
        except subprocess.CalledProcessError as e:
            raise CondaEnvironmentError(f"Failed to create environment: {e}")

    def create_environment_minimal(self) -> None:
        """Create minimal conda environment with essential packages"""
        logger.info(f"Creating minimal conda environment '{self.env_name}'")

        packages = [
            "python=3.11",
            "jupyter",
            "notebook",
            "jupyterlab",
            "ipykernel",
            "numpy",
            "pandas",
            "matplotlib"
        ]

        try:
            cmd = ["conda", "create", "-n", self.env_name, "-c", "conda-forge"] + packages + ["-y"]
            subprocess.run(cmd, check=True)
            logger.info(f"Successfully created minimal environment '{self.env_name}'")
        except subprocess.CalledProcessError as e:
            raise CondaEnvironmentError(f"Failed to create minimal environment: {e}")

    def install_requirements_txt(self) -> None:
        """Install additional packages from requirements.txt if it exists"""
        if not self.requirements_file.exists():
            return

        logger.info(f"Installing packages from {self.requirements_file}")

        try:
            subprocess.run([
                "conda", "run", "-n", self.env_name,
                "pip", "install", "-r", str(self.requirements_file)
            ], check=True)
            logger.info("Successfully installed requirements.txt packages")
        except subprocess.CalledProcessError as e:
            logger.warning(f"Failed to install requirements.txt: {e}")

    def register_jupyter_kernel(self) -> None:
        """Register the conda environment as a Jupyter kernel"""
        logger.info(f"Registering Jupyter kernel for environment '{self.env_name}'")

        try:
            subprocess.run([
                "conda", "run", "-n", self.env_name,
                "python", "-m", "ipykernel", "install", "--user",
                "--name", self.env_name,
                "--display-name", f"Python ({self.env_name})"
            ], check=True)
            logger.info(f"Successfully registered kernel '{self.env_name}'")
        except subprocess.CalledProcessError as e:
            logger.warning(f"Failed to register kernel: {e}")

    def create_notebook_config(self) -> None:
        """Create basic Jupyter notebook configuration"""
        jupyter_dir = self.project_folder / ".jupyter"
        jupyter_dir.mkdir(exist_ok=True)

        config_content = f'''# Jupyter Notebook Configuration for {self.env_name}
c.NotebookApp.notebook_dir = r"{self.project_folder}"
c.NotebookApp.open_browser = True
c.NotebookApp.port = 8888
'''

        config_file = jupyter_dir / "jupyter_notebook_config.py"
        with open(config_file, 'w') as f:
            f.write(config_content)

        logger.info(f"Created Jupyter config at {config_file}")

    def create_launch_script(self) -> Path:
        """Create a launch script for easy notebook access"""
        if sys.platform == "win32":
            script_name = "launch_jupyter.bat"
            script_content = f'''@echo off
echo Starting Jupyter Lab for {self.env_name}...
conda activate {self.env_name}
jupyter lab --notebook-dir="{self.project_folder}"
pause
'''
        else:
            script_name = "launch_jupyter.sh"
            script_content = f'''#!/bin/bash
echo "Starting Jupyter Lab for {self.env_name}..."
conda activate {self.env_name}
jupyter lab --notebook-dir="{self.project_folder}"
'''

        script_path = self.project_folder / script_name
        with open(script_path, 'w') as f:
            f.write(script_content)

        if not sys.platform == "win32":
            script_path.chmod(0o755)

        logger.info(f"Created launch script at {script_path}")
        return script_path

    def provision(self, force: bool = False, minimal: bool = False, launch: bool = True) -> None:
        """
        Main provisioning method that orchestrates the entire process
        """
        logger.info(f"🐍 Provisioning conda environment for {self.project_folder}")

        # Check prerequisites
        if not self.check_conda_available():
            logger.warning("⚠️  Conda not found on your system")

            # Offer to install Miniconda
            if self.install_miniconda():
                # Check again after installation
                if not self.check_conda_available():
                    logger.error("❌ Conda still not available after installation")
                    logger.info("💡 Try restarting your terminal and running the script again")
                    raise CondaEnvironmentError("Conda installation completed but not yet available in PATH")
            else:
                raise CondaEnvironmentError("Conda is not available. Please install Anaconda or Miniconda manually.")

        # Create project folder if it doesn't exist
        self.project_folder.mkdir(parents=True, exist_ok=True)

        # Check if environment already exists
        if self.environment_exists():
            if not force:
                logger.warning(f"Environment '{self.env_name}' already exists. Use --force to recreate.")
                if launch:
                    self.launch_jupyter()
                return
            else:
                logger.info(f"Removing existing environment '{self.env_name}'")
                subprocess.run(["conda", "env", "remove", "-n", self.env_name, "-y"], check=True)

        try:
            # Create environment
            if minimal or not self.env_file.exists():
                if not minimal and not self.env_file.exists():
                    # Try to import yaml, create default if available
                    try:
                        import yaml
                        self.create_default_environment_yml()
                        self.create_environment_from_yml()
                    except ImportError:
                        logger.info("PyYAML not available, creating minimal environment")
                        self.create_environment_minimal()
                else:
                    self.create_environment_minimal()
            else:
                self.create_environment_from_yml()

            # Install additional packages
            self.install_requirements_txt()

            # Setup Jupyter
            self.register_jupyter_kernel()
            self.create_notebook_config()

            # Create launch script
            launch_script = self.create_launch_script()

            logger.info("✅ Environment provisioning completed successfully!")
            logger.info(f"📁 Project folder: {self.project_folder}")
            logger.info(f"🐍 Environment name: {self.env_name}")
            logger.info(f"🚀 Launch script: {launch_script}")

            # Launch Jupyter if requested
            if launch:
                self.launch_jupyter()

        except Exception as e:
            logger.error(f"❌ Provisioning failed: {e}")
            raise

    def launch_jupyter(self) -> None:
        """Launch Jupyter Lab in the environment"""
        logger.info(f"🚀 Launching Jupyter Lab for environment '{self.env_name}'...")

        try:
            subprocess.run([
                "conda", "run", "-n", self.env_name,
                "jupyter", "lab",
                "--notebook-dir", str(self.project_folder)
            ])
        except KeyboardInterrupt:
            logger.info("Jupyter Lab stopped by user")
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to launch Jupyter Lab: {e}")


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Provision conda environment for Jupyter notebooks",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Create environment for current directory
  python gimmeconda.py .

  # Create environment for specific project
  python gimmeconda.py /path/to/my-project

  # Show help
  python gimmeconda.py help

  # Create minimal environment (faster)
  python gimmeconda.py ./data-analysis --minimal

  # Recreate existing environment
  python gimmeconda.py ./ml-project --force

  # Create but don't launch Jupyter
  python gimmeconda.py ./research --no-launch

Note: Use 'help' to display this help message.

🤖 WHAT THIS SCRIPT DOES:
This script sets up a complete data science environment for you. Just point it
at a folder and it creates everything you need to start doing data analysis
with Python and Jupyter notebooks.

📝 PLAIN ENGLISH EXAMPLES:

• "I want to analyze some data in my Documents folder"
  → python gimmeconda.py C:/Users/YourName/Documents/my-analysis

• "I want to start a machine learning project"
  → python gimmeconda.py ./ml-project

• "I just want to see what would happen first"
  → python gimmeconda.py ./test-project --dry-run

• "I messed up, recreate everything from scratch"
  → python gimmeconda.py ./my-project --force

• "Create the environment but don't open Jupyter yet"
  → python gimmeconda.py ./my-project --no-launch

• "I want a quick setup with just the basics"
  → python gimmeconda.py ./quick-analysis --minimal

🎯 AFTER RUNNING THIS SCRIPT YOU GET:
✅ A Python environment with pandas, numpy, matplotlib installed
✅ Jupyter Lab ready to use
✅ A launch script to easily restart Jupyter later
✅ Your web browser opens with Jupyter running
✅ Everything saved in your specified folder
        """
    )

    parser.add_argument(
        'folder',
        type=Path,
        help='Project folder for the Jupyter environment'
    )

    parser.add_argument(
        '--env-name',
        type=str,
        help='Custom environment name (default: jupyter_<folder_name>)'
    )

    parser.add_argument(
        '--force',
        action='store_true',
        help='Force recreation of existing environment'
    )

    parser.add_argument(
        '--minimal',
        action='store_true',
        help='Create minimal environment (no environment.yml)'
    )

    parser.add_argument(
        '--no-launch',
        action='store_true',
        help="Don't launch Jupyter after setup"
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )

    # Handle special 'help' command before parsing
    if len(sys.argv) > 1 and sys.argv[1] == 'help':
        parser.print_help()
        sys.exit(0)

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    try:
        provisioner = CondaProvisioner(args.folder, args.env_name)
        provisioner.provision(
            force=args.force,
            minimal=args.minimal,
            launch=not args.no_launch
        )

    except CondaEnvironmentError as e:
        logger.error(f"❌ {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        logger.info("❌ Operation cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"💥 Unexpected error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()