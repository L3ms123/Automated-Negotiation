from __future__ import annotations

import random
from pathlib import Path

import domains
from domain_generator import generate_domain
from tournament_v2 import DomainEntry, domain_entry


BASE_DIR = Path(__file__).resolve().parent


def make_example_domain(domain_id: int, strict: bool = False) -> DomainEntry:
    return domain_entry(domain_id, domains.get_example_domain(), strict=strict)


def load_folder_domain(
    domain_id: int,
    folder_path: str,
    strict: bool = False,
) -> DomainEntry:
    path = Path(folder_path)
    if not path.is_absolute():
        path = BASE_DIR / path
    return domain_entry(domain_id, domains.load_domain_from_folder(str(path)), strict=strict)


def generate_domain_with_retries(
    max_attempts: int = 100,
    **kwargs,
) -> domains.NegotiationDomain:
    last_error = None
    for _attempt in range(max_attempts):
        try:
            return generate_domain(**kwargs)
        except Exception as exc:
            last_error = exc
    raise RuntimeError(
        f"Could not generate domain after {max_attempts} attempts: {kwargs}"
    ) from last_error


def build_generated_domains(
    start_domain_id: int,
    count: int,
    seed: int | None = None,
    name_prefix: str = "generated",
    min_num_issues: int = 3,
    max_num_issues: int = 5,
    min_issue_size: int = 3,
    max_issue_size: int = 5,
    max_util_sum: float = 2.0,
    strict: bool = False,
    max_attempts: int = 100,
) -> list[DomainEntry]:
    if seed is not None:
        random.seed(seed)

    domain_entries = []
    for index in range(count):
        generated_domain = generate_domain_with_retries(
            max_attempts=max_attempts,
            domain_name=f"{name_prefix}_{index + 1}",
            min_num_issues=min_num_issues,
            max_num_issues=max_num_issues,
            min_issue_size=min_issue_size,
            max_issue_size=max_issue_size,
            max_util_sum=max_util_sum,
            strict=strict,
        )
        domain_entries.append(
            domain_entry(start_domain_id + index, generated_domain, strict=strict)
        )
    return domain_entries


def build_generated_grid_domains(
    start_domain_id: int = 0,
    num_domains: int = 30,
    seed: int | None = 42,
    min_num_issues: int = 3,
    max_num_issues: int = 5,
    min_issue_size: int = 3,
    max_issue_size: int = 5,
    max_util_sums: list[float] | None = None,
    strict_values: list[bool] | None = None,
    max_attempts: int = 100,
) -> list[DomainEntry]:
    if seed is not None:
        random.seed(seed)

    max_util_sums = max_util_sums or [1.1, 1.25, 1.5, 1.75, 2.0]
    strict_values = strict_values or [False, True]

    domain_entries = []
    domain_id = start_domain_id
    cell_index = 0
    while len(domain_entries) < num_domains:
        max_util_sum = max_util_sums[cell_index % len(max_util_sums)]
        strict = strict_values[(cell_index // len(max_util_sums)) % len(strict_values)]
        generated_domain = generate_domain_with_retries(
            max_attempts=max_attempts,
            domain_name=(
                f"generated_{len(domain_entries) + 1}_"
                f"u{max_util_sum:g}_strict{int(strict)}"
            ),
            min_num_issues=min_num_issues,
            max_num_issues=max_num_issues,
            min_issue_size=min_issue_size,
            max_issue_size=max_issue_size,
            max_util_sum=max_util_sum,
            strict=strict,
        )
        domain_entries.append(domain_entry(domain_id, generated_domain, strict=strict))
        domain_id += 1
        cell_index += 1
    return domain_entries
