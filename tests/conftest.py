"""No sys.path wiring needed: tests import the installed ``inherit`` package.

With a checkout, run ``pip install -e .[test]`` first, then ``pytest``.
(Earlier this file added agent-hub/ops to sys.path; the package now lives in
this repository, per ARCHITECTURE.md, so that hack is retired.)
"""
