"""Installs the libraries, loads demo data on first run, then starts ResolveIQ."""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
venv = root / '.venv'
python = venv / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')


def run(*args):
    subprocess.check_call([str(a) for a in args], cwd=root)


if not python.exists():
    run(sys.executable, '-m', 'venv', venv)
run(python, '-m', 'pip', 'install', '-r', 'requirements.txt')
# seed.py erases all tables, so only run it on an empty database
run(python, '-c',
    'from app import create_app; from app.models.user import User; import seed;'
    'app = create_app(); app.app_context().push();'
    'User.query.first() or seed.seed()')
print('ResolveIQ is starting at http://127.0.0.1:5000')
run(python, 'run.py')
