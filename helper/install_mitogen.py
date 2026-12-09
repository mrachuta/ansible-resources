#!/usr/bin/env python3
"""Install a specified Mitogen release into the existing 'ansible' virtualenv.

Usage: python3 helper/install_mitogen.py 0.3.37
Uses the active 'ansible' environment, otherwise $WORKON_HOME/ansible or
$HOME/python_envs/ansible. Enables Mitogen in the active Ansible configuration
after installation, creating ~/.ansible.cfg if none exists. Use --config PATH
to choose a different file. Does not install Ansible dependencies.
"""

import argparse
import configparser
from importlib import import_module, metadata, util
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


def release_version(value):
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", value):
        raise argparse.ArgumentTypeError("version must have the form X.Y.Z, for example 0.3.37")
    return value


def pip_tls_options():
    try:
        import_module("pip._vendor.truststore")
    except ImportError:
        # Older pip versions and unsupported platforms may not use truststore.
        pass
    except ValueError as error:
        if str(error) != "check_hostname requires server_hostname":
            raise
        print("Warning: pip's truststore probe is incompatible with this Python SSL runtime; "
              "using legacy-certs (certifi), with certificate verification still enabled.", file=sys.stderr)
        return ["--use-deprecated=legacy-certs"]
    return []


def configuration_path(explicit):
    requested = explicit or os.environ.get("ANSIBLE_CONFIG")
    if requested:
        path = Path(os.path.expandvars(str(requested))).expanduser()
        return (path / "ansible.cfg" if path.is_dir() else path).resolve()

    # Match Ansible's search order, including ignoring a world-writable cwd.
    candidates = []
    if not Path.cwd().stat().st_mode & stat.S_IWOTH:
        candidates.append(Path.cwd() / "ansible.cfg")
    candidates.extend([Path.home() / ".ansible.cfg", Path("/etc/ansible/ansible.cfg")])
    for path in candidates:
        if path.is_file() and os.access(path, os.R_OK):
            return path.resolve()
    return (Path.home() / ".ansible.cfg").resolve()


def update_configuration(path, strategy_dir):
    original = path.read_bytes() if path.exists() else None
    config = configparser.ConfigParser(interpolation=None)
    if original is not None:
        config.read_string(original.decode("utf-8"))
    had_defaults = config.has_section("defaults")
    if not had_defaults:
        config.add_section("defaults")

    # Replace obsolete Mitogen paths, but retain unrelated custom strategies.
    old_paths = config.get("defaults", "strategy_plugins", fallback="").split(os.pathsep)
    paths = [str(strategy_dir)]
    for entry in old_paths:
        entry = entry.strip()
        if entry and entry not in paths and Path(entry).parts[-3:] != ("ansible_mitogen", "plugins", "strategy"):
            paths.append(entry)
    settings = {"strategy_plugins": os.pathsep.join(paths), "strategy": "mitogen_linear"}
    if had_defaults and all(config.get("defaults", key, fallback=None) == value for key, value in settings.items()):
        print(f"Configuration already up to date: {path}")
        return
    for key, value in settings.items():
        config.set("defaults", key, value)

    path.parent.mkdir(parents=True, exist_ok=True)
    mode = stat.S_IMODE(path.stat().st_mode) if original is not None else 0o600
    if original is not None:
        # ConfigParser rewrites INI formatting/comments; keep an exact, private
        # backup of the original before modifying any existing configuration.
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + ".", suffix=".bak", delete=False) as backup:
            backup.write(original)
        print(f"Configuration backup: {backup.name}")

    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            config.write(output)
            output.flush()
            os.fsync(output.fileno())
        temporary.chmod(mode)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    print(f"Updated configuration: {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", type=release_version, help="Mitogen release, for example 0.3.37")
    parser.add_argument("--config", type=Path, help="Ansible configuration file to create or update")
    args = parser.parse_args()

    active = os.environ.get("VIRTUAL_ENV")
    if active:
        environment = Path(active)
        if environment.name != "ansible":
            raise SystemExit('Error: activate the "ansible" virtualenv or deactivate the current one first.')
    else:
        parent = Path(os.environ.get("WORKON_HOME") or Path.home() / "python_envs")
        environment = parent / "ansible"

    python = environment / "bin" / "python"
    if not (environment / "pyvenv.cfg").is_file() or not os.access(python, os.X_OK):
        raise SystemExit(f'Error: no virtualenv Python at {python}. Activate your existing "ansible" environment.')

    if sys.prefix == sys.base_prefix or Path(sys.prefix).resolve() != environment.resolve():
        # Re-run this same Python script under the target interpreter, without a
        # shell or embedded Python snippets. Reject a broken interpreter rather
        # than looping or falling back to a system-wide installation.
        if Path(sys.executable).absolute() == python.absolute():
            raise SystemExit("Error: the selected Python does not belong to the expected virtualenv.")
        os.execv(str(python), [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])

    if util.find_spec("pip") is None:
        subprocess.run([sys.executable, "-m", "ensurepip"], check=True)

    # pip downloads and extracts both packages into this environment's
    # site-packages, without changing Ansible or its dependency versions.
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
         "--no-input", "--no-deps", *pip_tls_options(), f"mitogen=={args.version}"],
        check=True,
    )

    installed = metadata.version("mitogen")
    if installed != args.version:
        raise SystemExit("Error: installed Mitogen version does not match the requested version.")
    package = util.find_spec("ansible_mitogen")
    if package is None or package.origin is None:
        raise SystemExit("Error: ansible_mitogen was not installed.")
    strategy_dir = Path(package.origin).parent / "plugins" / "strategy"
    if not (strategy_dir / "mitogen_linear.py").is_file():
        raise SystemExit("Error: the Mitogen Ansible strategy plugin is missing.")

    print(f"Installed Mitogen {installed} in {sys.prefix}")
    update_configuration(configuration_path(args.config), strategy_dir)
    print(f"Mitogen strategy directory: {strategy_dir}")
    print("Enabled strategy: mitogen_linear")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
    except configparser.Error:
        sys.exit("Error: invalid INI configuration; no configuration file was written.")
    except OSError as error:
        sys.exit(f"Error: {error}")
