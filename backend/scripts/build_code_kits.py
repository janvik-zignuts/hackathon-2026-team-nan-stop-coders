"""Build the kits for candidate code at E2B: computers with everything installed.

Run with: python -m scripts.build_code_kits            all four
          python -m scripts.build_code_kits frontend   only one, after a change

Then set E2B_KITS_READY=true in the environment of the API and the worker. A candidate has
no internet in the sandbox, so a new package is added here and the kit is built again.
"""

import sys
from pathlib import Path

from e2b import Template, default_build_logger
from src.e2b.config import e2b_settings
from src.projects.constants import CODE_KIT, KITS, PROJECT_FOLDER, ProjectKit

KIT_FILES = Path(__file__).parent / "kits"
NODE_VERSION = "24"
PYTHON_VERSION = "3.13"
# The program of a candidate runs as this user, and has to write there
OWN_FOLDER = f"chown -R user:user {PROJECT_FOLDER}"


def _code_template():
    # Python, Node and C++ are already part of the image by E2B
    return (
        Template()
        .from_base_image()
        .apt_install(["default-jdk-headless", "g++"], no_install_recommends=True)
    )


def _node_template(kit: ProjectKit):
    return (
        Template(file_context_path=KIT_FILES / kit)
        .from_node_image(NODE_VERSION)
        .copy(".", PROJECT_FOLDER)
        .set_workdir(PROJECT_FOLDER)
        .run_cmd(f"npm install --no-audit --no-fund && {OWN_FOLDER}", user="root")
    )


def _python_template():
    return (
        Template(file_context_path=KIT_FILES / ProjectKit.PYTHON)
        .from_python_image(PYTHON_VERSION)
        .copy(".", PROJECT_FOLDER)
        .set_workdir(PROJECT_FOLDER)
        .run_cmd(
            f"pip install --no-cache-dir -r requirements.txt && {OWN_FOLDER}",
            user="root",
        )
    )


TEMPLATES = {
    CODE_KIT: _code_template,
    KITS[ProjectKit.FRONTEND].template: lambda: _node_template(ProjectKit.FRONTEND),
    KITS[ProjectKit.NODE].template: lambda: _node_template(ProjectKit.NODE),
    KITS[ProjectKit.PYTHON].template: _python_template,
}


def main() -> None:
    if not e2b_settings.is_configured:
        raise SystemExit("Set E2B_API_KEY first")
    wanted = [f"verviq-{name}" for name in sys.argv[1:]] or list(TEMPLATES)
    if unknown := set(wanted) - TEMPLATES.keys():
        raise SystemExit(f"Unknown kit: {', '.join(sorted(unknown))}")
    for name in wanted:
        print(f"Building {name}")
        Template.build(
            TEMPLATES[name](),
            name,
            cpu_count=2,
            memory_mb=2048,
            on_build_logs=default_build_logger(),
            api_key=e2b_settings.E2B_API_KEY.get_secret_value().strip(),
        )


if __name__ == "__main__":
    main()
