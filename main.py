"""Launch HireMind with the project interpreter, even from VS Code's default Python."""
from pathlib import Path
import subprocess
import sys

def main():
    root=Path(__file__).resolve().parent
    python=root/'.venv'/'Scripts'/'python.exe'
    if python.exists() and Path(sys.executable).resolve()!=python.resolve():
        return subprocess.call([str(python),str(root/'main.py'),*sys.argv[1:]],cwd=root)
    from launch import serve
    serve(open_browser='--no-browser' not in sys.argv)
    return 0

if __name__=='__main__':
    raise SystemExit(main())
