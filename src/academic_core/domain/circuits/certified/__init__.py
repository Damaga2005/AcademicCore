"""Correctly rounded binary64 evaluators, certified per call.

The Decimal engines (``circuits.rf``, ``circuits.comms``, ``circuits.satcom``, ``circuits.math``) are float-free
by contract (``tests/test_f8p3_rf.py`` and siblings).  The evaluators here take and return binary64 numbers
by design, so they live in their own package (moved 2026-12-21) and only import constants from the engines.
"""
