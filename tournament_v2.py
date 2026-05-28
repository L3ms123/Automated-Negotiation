from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
import random
from typing import Callable

from agents import Agent
import domains
import nego_simulator
from results_utils import create_tournament_run_dir, tournament_csv_path, agent_configs_csv_path


AgentFactory = Callable[[domains.NegotiationDomain, int], Agent]


@dataclass(frozen=True)
class AgentConfig:
    name: str
    factory: AgentFactory
    parameters: dict | None = None


@dataclass(frozen=True)
class DomainEntry:
    domain_id: int
    domain: domains.NegotiationDomain
    strict: bool = False


CSV_HEADER = (
    "Agent 1;Agent 2;Domain ID;Domain;Agreement?;Util 1;Util 2;"
    "num_issues;competitiveness (max util sum): strict"
)



def _domain_competitiveness(domain: domains.NegotiationDomain) -> float:
    return max(
        domain.utility_functions[0].get_utility(offer) + domain.utility_functions[1].get_utility(offer)
        for offer in domain.offer_space.get_all_offers()
    )


def domain_entry(
    domain_id: int,
    domain: domains.NegotiationDomain,
    strict: bool = False,
) -> DomainEntry:
    return DomainEntry(domain_id=domain_id, domain=domain, strict=strict)


def _normalize_domains(
    domain_list: list[domains.NegotiationDomain] | list[DomainEntry],
) -> list[DomainEntry]:
    if len(domain_list) == 0:
        raise ValueError("domain_list cannot be empty.")

    if isinstance(domain_list[0], DomainEntry):
        return domain_list

    return [DomainEntry(domain_id=index, domain=domain, strict=False) for index, domain in enumerate(domain_list)]


def _format_util(value: float) -> str:
    return f"{value:.4f}"


def _build_csv_row(
    agent_1: str,
    agent_2: str,
    domain_entry: DomainEntry,
    agreement: tuple[str, ...] | None,
    util_1: float,
    util_2: float,
    num_issues: int,
    competitiveness: float,
) -> str:
    agreement_label = "YES" if agreement is not None else "NO"
    strict_label = "YES" if domain_entry.strict else "NO"
    return (
        f"{agent_1};{agent_2};{domain_entry.domain_id};{domain_entry.domain.domain_name};"
        f"{agreement_label};{_format_util(util_1)};{_format_util(util_2)};"
        f"{num_issues};{_format_util(competitiveness)}:{strict_label}"
    )


def _format_parameter_value(value) -> str:
    if value is None:
        return "None"
    return str(value)


def _save_agent_configs_csv(
    agent_configs: list[AgentConfig],
    run_dir: Path,
    tournament_name: str,
) -> Path:
    path = agent_configs_csv_path(run_dir, tournament_name)
    with open(path, "w", newline="", encoding="utf-8") as csv_file:
        csv_file.write("sep=;\n")
        writer = csv.writer(csv_file, delimiter=";")
        writer.writerow(["Agent Index", "Agent", "Parameter", "Value"])
        for index, config in enumerate(agent_configs, start=1):
            parameters = config.parameters or {}
            if len(parameters) == 0:
                writer.writerow([index, config.name, "", ""])
                continue
            for parameter, value in parameters.items():
                writer.writerow([index, config.name, parameter, _format_parameter_value(value)])
    return path


def _print_tournament_header(
    agent_configs: list[AgentConfig],
    domain_entries: list[DomainEntry],
    num_negotiations: int,
    deadline: float,
    experiment_seed: int,
    num_repetitions: int,
) -> None:
    agent_names = ", ".join(config.name for config in agent_configs)
    max_minutes = (num_negotiations * deadline) / 60

    print()
    print("=" * 88)
    print(" NEGOTIATION TOURNAMENT")
    print("=" * 88)
    print(f" Agents ({len(agent_configs)}): {agent_names}")
    print(f" Domains: {len(domain_entries)}")
    print(f" Matchups per domain: {len(agent_configs) * len(agent_configs)}")
    print(f" Repetitions per matchup: {num_repetitions}")
    print(f" Total negotiations: {num_negotiations}")
    print(f" Deadline per negotiation: {deadline}s")
    print(f" Estimated max duration: {max_minutes:.1f} minutes")
    print(f" Experiment seed: {experiment_seed}")
    print("=" * 88)
    print()


def _print_domain_header(
    domain_entry: DomainEntry,
    num_issues: int,
    competitiveness: float,
) -> None:
    strict_label = "yes" if domain_entry.strict else "no"
    print("-" * 88)
    print(
        f" Domain [{domain_entry.domain_id}] {domain_entry.domain.domain_name} | "
        f"Issues: {num_issues} | "
        f"Competitiveness (max util sum): {_format_util(competitiveness)} | "
        f"Strict: {strict_label}"
    )
    print("-" * 88)


def _print_negotiation_result(
    agent_1: str,
    agent_2: str,
    agreement: tuple[str, ...] | None,
    util_1: float,
    util_2: float,
    repetition: int,
    num_repetitions: int,
) -> None:
    outcome = "AGREEMENT" if agreement is not None else "NO DEAL"
    rep_label = f"rep {repetition}/{num_repetitions}" if num_repetitions > 1 else ""
    print(
        f"  {agent_1:<22} vs {agent_2:<22} -> {outcome:<10} | "
        f"Util 1: {_format_util(util_1)} | Util 2: {_format_util(util_2)}"
        + (f" | {rep_label}" if rep_label else "")
    )


def run_tournament_v2(
    domain_list: list[domains.NegotiationDomain] | list[DomainEntry],
    agent_configs: list[AgentConfig],
    deadline: float = 10,
    max_rounds: float = float("inf"),
    num_repetitions: int = 1,
    seed: int | None = None,
    tournament_name: str | None = None,
    output_file: str | Path | None = None,
) -> Path:
    """
    Run a reusable negotiation tournament.

    Args:
        domain_list: Domains to evaluate.
        agent_configs: List of named agent factories. Each factory receives (domain, role_index).
        deadline: Time deadline in seconds for each negotiation.
        max_rounds: Maximum rounds per negotiation.
        num_repetitions: How many times to repeat each (domain, agent_1, agent_2) matchup.
        seed: Optional seed for reproducibility. If None, one is generated.
        tournament_name: Optional run name. Used as folder and file prefix under results/.
        output_file: Optional override for the tournament CSV path.

    Returns:
        Path to the run directory containing the tournament CSV.
    """
    if len(agent_configs) == 0:
        raise ValueError("agent_configs cannot be empty.")
    if num_repetitions < 1:
        raise ValueError("num_repetitions must be at least 1.")

    domain_entries = _normalize_domains(domain_list)
    experiment_seed = seed if seed is not None else random.randint(0, 10**9 - 1)
    random.seed(experiment_seed)

    if output_file is not None:
        csv_path = Path(output_file)
        run_dir = csv_path.parent
        resolved_name = csv_path.stem
        run_dir.mkdir(parents=True, exist_ok=True)
    else:
        run_dir, resolved_name = create_tournament_run_dir(tournament_name)
        csv_path = tournament_csv_path(run_dir, resolved_name)
    agent_configs_path = _save_agent_configs_csv(agent_configs, run_dir, resolved_name)
    with open(csv_path, "a", encoding="utf-8") as file:
        file.write("sep=;\n")
        file.write(CSV_HEADER + "\n")

    num_matchups = len(domain_entries) * len(agent_configs) * len(agent_configs)
    num_negotiations = num_matchups * num_repetitions
    _print_tournament_header(
        agent_configs,
        domain_entries,
        num_negotiations,
        deadline,
        experiment_seed,
        num_repetitions,
    )

    for domain_entry in domain_entries:
        domain = domain_entry.domain
        num_issues = len(domain.offer_space.issues)
        competitiveness = _domain_competitiveness(domain)
        _print_domain_header(domain_entry, num_issues, competitiveness)

        for config_0 in agent_configs:
            for config_1 in agent_configs:
                for repetition in range(1, num_repetitions + 1):
                    agent_0 = config_0.factory(domain, 0)
                    agent_1 = config_1.factory(domain, 1)

                    agreement, _final_round, _end_time = nego_simulator.run_simulation(
                        [agent_0, agent_1], deadline, max_rounds
                    )

                    if agreement is not None:
                        util_1 = domain.utility_functions[0].get_utility(agreement)
                        util_2 = domain.utility_functions[1].get_utility(agreement)
                    else:
                        util_1 = domain.reservation_values[0]
                        util_2 = domain.reservation_values[1]

                    _print_negotiation_result(
                        config_0.name,
                        config_1.name,
                        agreement,
                        util_1,
                        util_2,
                        repetition,
                        num_repetitions,
                    )

                    line = _build_csv_row(
                        config_0.name,
                        config_1.name,
                        domain_entry,
                        agreement,
                        util_1,
                        util_2,
                        num_issues,
                        competitiveness,
                    )
                    with open(csv_path, "a", encoding="utf-8") as file:
                        file.write(line + "\n")

        print()

    print("=" * 88)
    print(" Tournament finished!")
    print(f" Run directory: {run_dir}")
    print(f" Tournament CSV: {csv_path}")
    print(f" Agent configs CSV: {agent_configs_path}")
    print("=" * 88)
    return run_dir
