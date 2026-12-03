"""Benchmark scenario registry."""

from __future__ import annotations

from .s1_multistory_build import SCENARIO as S1
from .s2_verification_gate import SCENARIO as S2
from .s3_autoresearch_opt import SCENARIO as S3
from .s4_stall_circuit_breaker import SCENARIO as S4
from .s5_parallel_dag_swarm import SCENARIO as S5

ALL_SCENARIOS = [S1, S2, S3, S4, S5]
