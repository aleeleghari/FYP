import os
import sys

# Project root = the folder containing gauge_parser.py / smell_analysis.py.
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pytest


@pytest.fixture(scope="session")
def project_root():
    return PROJECT_ROOT
