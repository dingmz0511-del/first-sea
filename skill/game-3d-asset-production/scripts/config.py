"""Resolve where a production run lives.

Every script in this skill reads paths from here, so the same code works for any
game project: point G3D_PROJECT_DIR at the project's asset folder.

Layout the skill expects inside G3D_PROJECT_DIR:
    monster_jobs.json           <- the project's asset manifest (per project, NOT part of the skill)
    art_output/
        batch_progress.json     <- checkpoint, the thing a future agent resumes from
        manifest.json           <- delivery manifest
        <asset_id>/
            images/  raw/  rig/  animations/  release/  previews/

Override the Tripo credential file with G3D_JWT_FILE (defaults to ./jwt.txt).
"""
import os


def _project_dir():
    d = os.environ.get("G3D_PROJECT_DIR")
    if not d:
        raise SystemExit(
            "G3D_PROJECT_DIR is not set. Point it at the folder that holds "
            "monster_jobs.json and art_output/, e.g.\n"
            '  export G3D_PROJECT_DIR="/path/to/MyGame_AssetProduction"'
        )
    return os.path.abspath(d)


PROJECT_DIR = _project_dir()
ART = os.path.join(PROJECT_DIR, "art_output")
JOBS_FILE = os.path.join(PROJECT_DIR, "monster_jobs.json")
PROGRESS = os.path.join(ART, "batch_progress.json")
MANIFEST = os.path.join(ART, "manifest.json")
JWT_FILE = os.environ.get("G3D_JWT_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "jwt.txt"))


def ensure():
    os.makedirs(ART, exist_ok=True)
    for sub in ("images", "raw", "rig", "animations", "release", "previews"):
        pass
    return ART
