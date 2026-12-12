#!/usr/bin/env python3
"""CPU Scheduling Simulator — entry point."""
import os
import sys

# Ensure the project root is in the path
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from scheduler.ui.app import App


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
