from __future__ import annotations

from datetime import datetime

from agent_builders import (
    make_adaptive_agent,
    make_balanced_adaptive_agent,
    make_balanced_time_based_agent,
    make_micro_agent,
    make_micro_reproposing_agent,
    make_random_agent,
    make_time_based_agent,
)
from domain_builders import (
    build_generated_domains,
    build_generated_grid_domains,
    load_folder_domain,
    make_example_domain,
)
from tournament_v2 import AgentConfig, DomainEntry, run_tournament_v2


# ---------------------------------------------------------------------------
# Run configuration: edit this section for each experiment.
# ---------------------------------------------------------------------------

RUN_LABEL = "grid_run_v1"
NUM_REPETITIONS = 3
DEADLINE = 10
MAX_ROUNDS = float("inf")
TOURNAMENT_SEED = None
RUN_ANALYSIS = True
NUM_GENERATED_DOMAINS = 10


# Comment out, duplicate, or edit these lines to choose the tournament agents.
AGENT_CONFIGS: list[AgentConfig] = [
    make_balanced_adaptive_agent(
        name="BalancedAdaptiveAgent_simple",
        init_value=1.0,
        minimum_target_value=None,
        concession_param=0.6,
        opponent_utility_model="dummy",
        opponent_strategy_model="simple",
    ),
    make_balanced_adaptive_agent(
        name="BalancedAdaptiveAgent_tuned_demanding",
        init_value=1.0,
        minimum_target_value=None,
        concession_param=0.6,
        opponent_utility_model="dummy",
        opponent_strategy_model="tuned_demanding",
    ),
    make_balanced_adaptive_agent(
        name="BalancedAdaptiveAgent_tuned_soft",
        init_value=1.0,
        minimum_target_value=None,
        concession_param=0.6,
        opponent_utility_model="dummy",
        opponent_strategy_model="tuned_soft",
    ),
    make_adaptive_agent(
        name="AdaptiveAgent_simple",
        init_value=1.0,
        minimum_target_value=None,
        concession_param=0.6,
        opponent_utility_model="dummy",
        opponent_strategy_model="simple",
    ),
    make_adaptive_agent(
        name="AdaptiveAgent_tuned_demanding",
        init_value=1.0,
        minimum_target_value=None,
        concession_param=0.6,
        opponent_utility_model="dummy",
        opponent_strategy_model="tuned_demanding",
    ),
    make_adaptive_agent(
        name="AdaptiveAgent_tuned_soft",
        init_value=1.0,
        minimum_target_value=None,
        concession_param=0.6,
        opponent_utility_model="dummy",
        opponent_strategy_model="tuned_soft",
    ),
    # make_adaptive_agent(name="AdaptiveAgent_regression", concession_param=0.6, opponent_strategy_model="regression"),
    # make_micro_agent(name="MiCROAgent"),
    # make_time_based_agent(
    #     name="TimeBasedAgent",
    #     init_value=1.0,
    #     target_value=None,
    #     concession_param=0.5,
    #     opponent_utility_model="dummy",
    # ),
    # make_balanced_time_based_agent(
    #     name="BTAgent_c0.5",
    #     init_value=1.0,
    #     target_value=None,
    #     concession_param=0.5,
    #     opponent_utility_model="dummy",
    # ),
    # make_balanced_time_based_agent(
    #     name="BTAgent_c0.4",
    #     init_value=1.0,
    #     target_value=None,
    #     concession_param=0.4,
    #     opponent_utility_model="dummy",
    # ),
    # make_micro_reproposing_agent(name="MiCROAgentWithReproposing"),
    # make_random_agent(name="RandomAgent"),
    # make_time_based_agent(name="Boulware", concession_param=0.2),
    # make_time_based_agent(name="Conceder", concession_param=2.0),
    # make_adaptive_agent(name="AdaptiveFrequency", opponent_utility_model="frequency"),
]


# Comment out, duplicate, or edit these lines to choose the tournament domains.
DOMAIN_LIST: list[DomainEntry] = [
    *build_generated_grid_domains(
        start_domain_id=0,
        num_domains=NUM_GENERATED_DOMAINS,
        seed=42,
        min_num_issues=3,
        max_num_issues=5,
        min_issue_size=3,
        max_issue_size=5,
        max_util_sums=[1.1, 1.25, 1.5, 1.75, 2.0],
        strict_values=[False, True],
        max_attempts=100,
    ),
    # make_example_domain(domain_id=100, strict=False),
    # load_folder_domain(domain_id=101, folder_path="Domains/Cinema Date", strict=False),
    # *build_generated_domains(
    #     start_domain_id=200,
    #     count=5,
    #     seed=123,
    #     name_prefix="custom",
    #     min_num_issues=2,
    #     max_num_issues=4,
    #     min_issue_size=3,
    #     max_issue_size=5,
    #     max_util_sum=1.5,
    #     strict=False,
    #     max_attempts=100,
    # ),
]


def main() -> None:
    timestamp = datetime.now().strftime("%Y-%m-%d %H_%M_%S")
    tournament_name = f"{timestamp} {RUN_LABEL}"

    run_dir = run_tournament_v2(
        domain_list=DOMAIN_LIST,
        agent_configs=AGENT_CONFIGS,
        deadline=DEADLINE,
        max_rounds=MAX_ROUNDS,
        num_repetitions=NUM_REPETITIONS,
        seed=TOURNAMENT_SEED,
        tournament_name=tournament_name,
    )

    if RUN_ANALYSIS:
        from analyze_tournament_v2 import run_full_analysis

        run_full_analysis(run_dir)


if __name__ == "__main__":
    main()
