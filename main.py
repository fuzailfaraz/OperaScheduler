#!/usr/bin/env python3
"""Convenience root entry point for CPU Scheduling Simulator."""
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from scheduler.main import main

if __name__ == "__main__":
    main()
