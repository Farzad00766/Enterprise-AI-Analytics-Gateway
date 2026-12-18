"""H01 isolated bootstrap negative controls; no installed-package claim."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

HELPER = Path(__file__).resolve().parents[1] / "architecture/isolated_workspace.py"
PREFIX = f"import runpy; w=runpy.run_path({str(HELPER)!r}); "


@pytest.mark.parametrize("code,expected", [
    ("w['bootstrap'](); import eaag_domain; w['verify_origins'](); "
     "import sys; assert sys.flags.isolated==1; "
     "assert 'untrusted-path-must-be-ignored' not in sys.path", 0),
    ("w['PACKAGES']['eaag_domain']='packages/missing/src'; w['bootstrap']()", 1),
    ("w['bootstrap'](); import sys,types; "
     f"sys.modules['eaag_domain.fake']=types.SimpleNamespace(__file__={str(HELPER)!r}); "
     "w['verify_origins']()", 1),
    ("w['bootstrap'](); import sqlalchemy; import sys; "
     "assert 'sqlalchemy' not in sys.modules", 1),
])
def test_isolated_bootstrap_positive_and_negative_controls(code, expected):
    env = dict(os.environ, PYTHONPATH="untrusted-path-must-be-ignored")
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-c", PREFIX + code],
        capture_output=True, text=True, timeout=30, check=False, env=env,
    )
    assert result.returncode == expected, result.stderr


def test_bootstrap_refuses_nonisolated_python():
    result = subprocess.run(
        [sys.executable, "-B", "-c", PREFIX + "w['bootstrap']()"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode != 0
    assert "Python isolated mode required" in result.stderr
