from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import random
from typing import Callable

from analyze_tournament_v2 import run_full_analysis
from agents import Agent,RandomAgent,AdaptiveAgent,BalancedAdaptiveAgent,MiCROAgent,MiCROAgentWithReproposing,TimeBasedAgent,BalancedTimeBasedAgent
import domains
import nego_simulator
from opponent_strategy_models import OpponentStrategyModel, SimpleOpponentStrategyModel
from opponent_utility_models import DummyOpponentUtilityModel, OpponentUtilityModel
from results_utils import create_tournament_run_dir, tournament_csv_path


AgentFactory = Callable[[domains.NegotiationDomain, int], Agent]
OpponentUtilityModelFactory = Callable[[domains.NegotiationDomain, int], OpponentUtilityModel]
OpponentStrategyModelFactory = Callable[[domains.NegotiationDomain, int], OpponentStrategyModel]


@dataclass(frozen=True)
class AgentConfig:
    name: str
    factory: AgentFactory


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
        run_dir.mkdir(parents=True, exist_ok=True)
    else:
        run_dir, resolved_name = create_tournament_run_dir(tournament_name)
        csv_path = tournament_csv_path(run_dir, resolved_name)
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
    print("=" * 88)
    return run_dir


def build_default_agent_configs() -> list[AgentConfig]:
    """
    Default setup equivalent to the original tournament script.
    You can copy and edit this list to configure your own agents.
    """

    return [
        #make_random_agent_config("RandomAgent"),
        make_adaptive_agent_config("AdaptiveAgent"),
        make_micro_agent_config("MiCROAgent"),
        make_time_based_agent_config("TimeBasedAgent"),
        make_balanced_time_based_agent_config("BalancedTimeBasedAgent"),
        make_balanced_adaptive_agent_config("BalancedAdaptiveAgent"),
        make_micro_reproposing_agent_config("MiCROAgentWithReproposing"),
    ]


def make_random_agent_config(name: str = "RandomAgent") -> AgentConfig:
    def random_factory(domain: domains.NegotiationDomain, role_index: int) -> Agent:
        util_function = domain.utility_functions[role_index]
        rv = domain.reservation_values[role_index]
        return RandomAgent(domain.offer_space, util_function, rv, role_index, name)

    return AgentConfig(name=name, factory=random_factory)


def make_micro_agent_config(name: str = "MiCROAgent") -> AgentConfig:
    def micro_factory(domain: domains.NegotiationDomain, role_index: int) -> Agent:
        util_function = domain.utility_functions[role_index]
        rv = domain.reservation_values[role_index]
        return MiCROAgent(domain.offer_space, util_function, rv, role_index, name)

    return AgentConfig(name=name, factory=micro_factory)


def make_time_based_agent_config(
    name: str = "TimeBasedAgent",
    init_value: float = 1,
    target_value: float | None = None,
    concession_param: float = 0.5,
    opponent_utility_model_factory: OpponentUtilityModelFactory | None = None,
) -> AgentConfig:
    def default_opp_utility_factory(domain: domains.NegotiationDomain, role_index: int) -> OpponentUtilityModel:
        opponent_util_function = domain.utility_functions[1 - role_index]
        return DummyOpponentUtilityModel(domain.offer_space, opponent_util_function)

    opp_utility_factory = opponent_utility_model_factory or default_opp_utility_factory

    def time_based_factory(domain: domains.NegotiationDomain, role_index: int) -> Agent:
        util_function = domain.utility_functions[role_index]
        rv = domain.reservation_values[role_index]
        configured_target_value = target_value if target_value is not None else rv
        opp_model = opp_utility_factory(domain, role_index)
        return TimeBasedAgent(
            domain.offer_space,
            util_function,
            rv,
            role_index,
            opp_model,
            init_value,
            configured_target_value,
            concession_param,
            name,
        )

    return AgentConfig(name=name, factory=time_based_factory)


def make_adaptive_agent_config(
    name: str = "AdaptiveAgent",
    init_value: float = 1,
    minimum_target_value: float | None = None,
    concession_param: float = 0.5,
    opponent_utility_model_factory: OpponentUtilityModelFactory | None = None,
    opponent_strategy_model_factory: OpponentStrategyModelFactory | None = None,
) -> AgentConfig:
    def default_opp_utility_factory(domain: domains.NegotiationDomain, role_index: int) -> OpponentUtilityModel:
        opponent_util_function = domain.utility_functions[1 - role_index]
        return DummyOpponentUtilityModel(domain.offer_space, opponent_util_function)

    def default_opp_strategy_factory(domain: domains.NegotiationDomain, role_index: int) -> OpponentStrategyModel:
        util_function = domain.utility_functions[role_index]
        return SimpleOpponentStrategyModel(domain.offer_space, util_function)

    opp_utility_factory = opponent_utility_model_factory or default_opp_utility_factory
    opp_strategy_factory = opponent_strategy_model_factory or default_opp_strategy_factory

    def adaptive_factory(domain: domains.NegotiationDomain, role_index: int) -> Agent:
        util_function = domain.utility_functions[role_index]
        rv = domain.reservation_values[role_index]
        configured_minimum_target_value = minimum_target_value if minimum_target_value is not None else rv
        opp_util_model = opp_utility_factory(domain, role_index)
        opp_strategy_model = opp_strategy_factory(domain, role_index)
        return AdaptiveAgent(
            domain.offer_space,
            util_function,
            rv,
            role_index,
            opp_util_model,
            opp_strategy_model,
            init_value,
            configured_minimum_target_value,
            concession_param,
            name,
        )

    return AgentConfig(name=name, factory=adaptive_factory)

def make_balanced_time_based_agent_config(
    name: str = "BalancedTimeBasedAgent",
    init_value: float = 1,
    target_value: float | None = None,
    concession_param: float = 0.5,
    opponent_utility_model_factory: OpponentUtilityModelFactory | None = None,
) -> AgentConfig:
    def default_opp_utility_factory(domain, role_index):
        opponent_util_function = domain.utility_functions[1 - role_index]
        return DummyOpponentUtilityModel(domain.offer_space, opponent_util_function)

    opp_utility_factory = opponent_utility_model_factory or default_opp_utility_factory

    def factory(domain, role_index):
        util_function = domain.utility_functions[role_index]
        rv = domain.reservation_values[role_index]
        configured_target_value = target_value if target_value is not None else rv
        opp_model = opp_utility_factory(domain, role_index)

        return BalancedTimeBasedAgent(
            domain.offer_space,
            util_function,
            rv,
            role_index,
            opp_model,
            init_value,
            configured_target_value,
            concession_param,
            name,
        )

    return AgentConfig(name=name, factory=factory)


def make_balanced_adaptive_agent_config(
    name: str = "BalancedAdaptiveAgent",
    init_value: float = 1,
    minimum_target_value: float | None = None,
    concession_param: float = 0.5,
    opponent_utility_model_factory: OpponentUtilityModelFactory | None = None,
    opponent_strategy_model_factory: OpponentStrategyModelFactory | None = None,
) -> AgentConfig:
    def default_opp_utility_factory(domain, role_index):
        opponent_util_function = domain.utility_functions[1 - role_index]
        return DummyOpponentUtilityModel(domain.offer_space, opponent_util_function)

    def default_opp_strategy_factory(domain, role_index):
        util_function = domain.utility_functions[role_index]
        return SimpleOpponentStrategyModel(domain.offer_space, util_function)

    opp_utility_factory = opponent_utility_model_factory or default_opp_utility_factory
    opp_strategy_factory = opponent_strategy_model_factory or default_opp_strategy_factory

    def factory(domain, role_index):
        util_function = domain.utility_functions[role_index]
        rv = domain.reservation_values[role_index]
        configured_minimum_target_value = minimum_target_value if minimum_target_value is not None else rv
        opp_util_model = opp_utility_factory(domain, role_index)
        opp_strategy_model = opp_strategy_factory(domain, role_index)

        return BalancedAdaptiveAgent(
            domain.offer_space,
            util_function,
            rv,
            role_index,
            opp_util_model,
            opp_strategy_model,
            init_value,
            configured_minimum_target_value,
            concession_param,
            name,
        )

    return AgentConfig(name=name, factory=factory)

def make_micro_reproposing_agent_config(name: str = "MiCROAgentWithReproposing") -> AgentConfig:
    def factory(domain, role_index):
        util_function = domain.utility_functions[role_index]
        rv = domain.reservation_values[role_index]
        return MiCROAgentWithReproposing(
            domain.offer_space,
            util_function,
            rv,
            role_index,
            name,
        )

    return AgentConfig(name=name, factory=factory)


if __name__ == "__main__":

    default_domains = [
        domain_entry(0, domains.get_example_domain()),
        domain_entry(1, domains.load_domain_from_folder("Domains/Cinema Date")),
    ]
    run_dir = run_tournament_v2(
        domain_list=default_domains,
        agent_configs=build_default_agent_configs(),
    )
    run_full_analysis(run_dir)
