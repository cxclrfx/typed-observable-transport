#!/usr/bin/env python3
"""Independent certificate for typed observable-annotation transport.

This program models two disjoint target domains:

* measurement-record references, transformed only by record reindexing; and
* signed single-qubit Pauli targets, transformed only by Clifford conjugation
  and qubit permutations.

It does not import or reproduce code from any quantum software project.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import deque
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Literal, TypeAlias

Axis: TypeAlias = Literal["X", "Y", "Z"]
SignedAxis: TypeAlias = tuple[int, Axis]
CliffordMap: TypeAlias = tuple[SignedAxis, SignedAxis, SignedAxis]

AXES: tuple[Axis, ...] = ("X", "Y", "Z")
AXIS_INDEX = {axis: index for index, axis in enumerate(AXES)}


@dataclass(frozen=True)
class RecordRef:
    lookback: int

    def __post_init__(self) -> None:
        if self.lookback >= 0:
            raise ValueError("record lookbacks must be negative")


@dataclass(frozen=True)
class PauliRef:
    axis: Axis
    qubit: int
    sign: int = 1

    def __post_init__(self) -> None:
        if self.axis not in AXES:
            raise ValueError(f"unsupported axis: {self.axis}")
        if self.qubit < 0:
            raise ValueError("qubit index must be non-negative")
        if self.sign not in (-1, 1):
            raise ValueError("sign must be -1 or +1")


Target: TypeAlias = RecordRef | PauliRef


IDENTITY: CliffordMap = ((1, "X"), (1, "Y"), (1, "Z"))
HADAMARD: CliffordMap = ((1, "Z"), (-1, "Y"), (1, "X"))
PHASE: CliffordMap = ((1, "Y"), (-1, "X"), (1, "Z"))


def apply_map(mapping: CliffordMap, pauli: PauliRef) -> PauliRef:
    sign, axis = mapping[AXIS_INDEX[pauli.axis]]
    return PauliRef(axis=axis, qubit=pauli.qubit, sign=pauli.sign * sign)


def compose_maps(after: CliffordMap, before: CliffordMap) -> CliffordMap:
    """Return the signed-axis action obtained by applying before, then after."""
    result: list[SignedAxis] = []
    for axis in AXES:
        sign1, axis1 = before[AXIS_INDEX[axis]]
        sign2, axis2 = after[AXIS_INDEX[axis1]]
        result.append((sign1 * sign2, axis2))
    return tuple(result)  # type: ignore[return-value]


def generate_single_qubit_cliffords() -> dict[CliffordMap, str]:
    names: dict[CliffordMap, str] = {IDENTITY: "I"}
    queue: deque[CliffordMap] = deque([IDENTITY])
    generators = ((HADAMARD, "H"), (PHASE, "S"))
    while queue:
        current = queue.popleft()
        for generator, letter in generators:
            nxt = compose_maps(generator, current)
            if nxt not in names:
                names[nxt] = names[current] + letter
                queue.append(nxt)
    return names


def inverse_map(mapping: CliffordMap, group: Iterable[CliffordMap]) -> CliffordMap:
    for candidate in group:
        if compose_maps(candidate, mapping) == IDENTITY and compose_maps(mapping, candidate) == IDENTITY:
            return candidate
    raise AssertionError("Clifford inverse was not found")


def shift_record_targets(targets: tuple[Target, ...], delta: int) -> tuple[Target, ...]:
    shifted: list[Target] = []
    for target in targets:
        if isinstance(target, RecordRef):
            shifted.append(RecordRef(target.lookback + delta))
        else:
            shifted.append(target)
    return tuple(shifted)


def conjugate_pauli_targets(
    targets: tuple[Target, ...], mapping: CliffordMap, qubit: int
) -> tuple[Target, ...]:
    transformed: list[Target] = []
    for target in targets:
        if isinstance(target, PauliRef) and target.qubit == qubit:
            transformed.append(apply_map(mapping, target))
        else:
            transformed.append(target)
    return tuple(transformed)


def permute_pauli_targets(targets: tuple[Target, ...], permutation: dict[int, int]) -> tuple[Target, ...]:
    transformed: list[Target] = []
    for target in targets:
        if isinstance(target, PauliRef):
            transformed.append(
                PauliRef(
                    axis=target.axis,
                    qubit=permutation.get(target.qubit, target.qubit),
                    sign=target.sign,
                )
            )
        else:
            transformed.append(target)
    return tuple(transformed)


def touched_qubits(targets: tuple[Target, ...]) -> set[int]:
    return {target.qubit for target in targets if isinstance(target, PauliRef)}


@dataclass
class CheckSummary:
    name: str
    cases: int
    passed: int
    failed: int
    observations: dict[str, int]


def check_clifford_transport(group: dict[CliffordMap, str]) -> CheckSummary:
    cases = 0
    passed = 0
    observations = {
        "naive_unchanged_is_wrong": 0,
        "basis_changes": 0,
        "sign_only_changes": 0,
        "exactly_unchanged": 0,
    }
    maps = tuple(group)
    for mapping in maps:
        inverse = inverse_map(mapping, maps)
        for axis in AXES:
            for sign in (-1, 1):
                original = PauliRef(axis=axis, qubit=0, sign=sign)
                for forward, backward in ((mapping, inverse), (inverse, mapping)):
                    cases += 1
                    transported = apply_map(forward, original)
                    restored = apply_map(backward, transported)
                    if restored == original:
                        passed += 1
                    if transported != original:
                        observations["naive_unchanged_is_wrong"] += 1
                    if transported.axis != original.axis:
                        observations["basis_changes"] += 1
                    elif transported.sign != original.sign:
                        observations["sign_only_changes"] += 1
                    else:
                        observations["exactly_unchanged"] += 1
    return CheckSummary(
        name="single_qubit_clifford_round_trip",
        cases=cases,
        passed=passed,
        failed=cases - passed,
        observations=observations,
    )


def check_clifford_composition(group: dict[CliffordMap, str]) -> CheckSummary:
    cases = 0
    passed = 0
    maps = tuple(group)
    for first in maps:
        for second in maps:
            composed = compose_maps(second, first)
            for axis in AXES:
                for sign in (-1, 1):
                    cases += 1
                    original = PauliRef(axis=axis, qubit=0, sign=sign)
                    sequential = apply_map(second, apply_map(first, original))
                    direct = apply_map(composed, original)
                    if sequential == direct:
                        passed += 1
    return CheckSummary(
        name="clifford_composition_law",
        cases=cases,
        passed=passed,
        failed=cases - passed,
        observations={},
    )


def check_swap_transport() -> CheckSummary:
    cases = 0
    passed = 0
    naive_wrong = 0
    for a, b in ((0, 1), (0, 2), (1, 2)):
        permutation = {a: b, b: a}
        for qubit in range(3):
            for axis in AXES:
                for sign in (-1, 1):
                    cases += 1
                    original = (PauliRef(axis=axis, qubit=qubit, sign=sign),)
                    transported = permute_pauli_targets(original, permutation)
                    restored = permute_pauli_targets(transported, permutation)
                    if restored == original:
                        passed += 1
                    if transported != original:
                        naive_wrong += 1
    return CheckSummary(
        name="swap_permutation_round_trip",
        cases=cases,
        passed=passed,
        failed=cases - passed,
        observations={"naive_unchanged_is_wrong": naive_wrong},
    )


def check_mixed_record_shift() -> CheckSummary:
    cases = 0
    passed = 0
    naive_type_corruptions = 0
    for lookback in (-1, -2, -3, -4):
        for delta in (-3, -2, -1, 1, 2, 3):
            if lookback + delta >= 0:
                continue
            for qubit in range(3):
                for axis in AXES:
                    for sign in (-1, 1):
                        cases += 1
                        original: tuple[Target, ...] = (
                            RecordRef(lookback),
                            PauliRef(axis=axis, qubit=qubit, sign=sign),
                        )
                        shifted = shift_record_targets(original, delta)
                        expected: tuple[Target, ...] = (
                            RecordRef(lookback + delta),
                            original[1],
                        )
                        if shifted == expected and isinstance(shifted[1], PauliRef):
                            passed += 1

                        # Representative untyped anti-pattern: reconstruct every
                        # payload item as a record reference after adding delta.
                        naive = (
                            RecordRef(lookback + delta),
                            RecordRef(-(qubit + 1)),
                        )
                        if not isinstance(naive[1], PauliRef):
                            naive_type_corruptions += 1
    return CheckSummary(
        name="mixed_target_record_shift",
        cases=cases,
        passed=passed,
        failed=cases - passed,
        observations={"naive_type_corruptions": naive_type_corruptions},
    )


def check_dependency_support() -> CheckSummary:
    cases = 0
    passed = 0
    for lookback in (-1, -2, -3, -4):
        cases += 1
        if touched_qubits((RecordRef(lookback),)) == set():
            passed += 1
    for qubit in range(3):
        for axis in AXES:
            for sign in (-1, 1):
                cases += 1
                if touched_qubits((PauliRef(axis=axis, qubit=qubit, sign=sign),)) == {qubit}:
                    passed += 1
    cases += 1
    mixed: tuple[Target, ...] = (RecordRef(-1), PauliRef("X", 0), PauliRef("Z", 2, -1))
    if touched_qubits(mixed) == {0, 2}:
        passed += 1
    return CheckSummary(
        name="typed_dependency_support",
        cases=cases,
        passed=passed,
        failed=cases - passed,
        observations={},
    )


def check_composite_inverse(group: dict[CliffordMap, str]) -> CheckSummary:
    cases = 0
    passed = 0
    maps = tuple(group)
    swap = {0: 1, 1: 0}
    for mapping in maps:
        inverse = inverse_map(mapping, maps)
        for axis in AXES:
            for qubit in (0, 1):
                for sign in (-1, 1):
                    for lookback in (-1, -2, -3, -4):
                        for delta in (-3, -2, -1):
                            cases += 1
                            original: tuple[Target, ...] = (
                                RecordRef(lookback),
                                PauliRef(axis=axis, qubit=qubit, sign=sign),
                            )
                            transformed = shift_record_targets(original, delta)
                            transformed = conjugate_pauli_targets(transformed, mapping, qubit)
                            transformed = permute_pauli_targets(transformed, swap)

                            restored = permute_pauli_targets(transformed, swap)
                            restored = conjugate_pauli_targets(restored, inverse, qubit)
                            restored = shift_record_targets(restored, -delta)
                            if restored == original:
                                passed += 1
    return CheckSummary(
        name="composed_transport_inverse",
        cases=cases,
        passed=passed,
        failed=cases - passed,
        observations={},
    )


def build_certificate(script_path: Path) -> dict[str, object]:
    group = generate_single_qubit_cliffords()
    if len(group) != 24:
        raise AssertionError(f"expected 24 single-qubit Clifford elements, got {len(group)}")

    checks = [
        check_clifford_transport(group),
        check_clifford_composition(group),
        check_swap_transport(),
        check_mixed_record_shift(),
        check_dependency_support(),
        check_composite_inverse(group),
    ]
    total_cases = sum(check.cases for check in checks)
    total_passed = sum(check.passed for check in checks)
    script_sha256 = hashlib.sha256(script_path.read_bytes()).hexdigest()
    return {
        "certificate": "typed-observable-transport-v1",
        "scope": {
            "single_qubit_clifford_elements": len(group),
            "target_domains": ["measurement_record", "signed_single_qubit_pauli"],
            "transport_operations": ["record_shift", "clifford_conjugation", "qubit_permutation"],
        },
        "summary": {
            "total_cases": total_cases,
            "passed": total_passed,
            "failed": total_cases - total_passed,
            "status": "PASS" if total_passed == total_cases else "FAIL",
        },
        "checks": [asdict(check) for check in checks],
        "reproducibility": {
            "python": "standard library only",
            "script": script_path.name,
            "script_sha256": script_sha256,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    script_path = Path(__file__).resolve()
    certificate = build_certificate(script_path)
    args.output.write_text(json.dumps(certificate, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(certificate["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
