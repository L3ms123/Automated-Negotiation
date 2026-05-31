from __future__ import annotations

import domains
from agents import (
    AdaptiveAgent,
    BalancedAdaptiveAgent,
    BalancedTimeBasedAgent,
    MiCROAgent,
    MiCROAgentWithReproposing,
    RandomAgent,
    TimeBasedAgent,
)

from opponent_strategy_models import (
    SimpleOpponentStrategyModel,
    RegressionOpponentStrategyModel,
    TunedSimpleOpponentStrategyModel,
)
from opponent_utility_models import DummyOpponentUtilityModel, FrequencyAnalysis, ImprovedFrequencyAnalysis
from tournament_v2 import AgentConfig


def _agent_inputs(domain: domains.NegotiationDomain, role_index: int):
    return (
        domain.offer_space,
        domain.utility_functions[role_index],
        domain.reservation_values[role_index],
    )

def _opponent_utility_model(
    domain: domains.NegotiationDomain,
    role_index: int,
    model: str,
):
    if model == "dummy":
        opponent_utility = domain.utility_functions[1 - role_index]
        return DummyOpponentUtilityModel(domain.offer_space, opponent_utility)
    if model == "frequency":
        return FrequencyAnalysis(domain.offer_space)
    if model == "frequency_improved":
        return ImprovedFrequencyAnalysis(domain.offer_space)
    raise ValueError("Unknown opponent utility model. Use 'dummy', 'frequency', or 'frequency_improved'.")


def _opponent_strategy_model(
    domain: domains.NegotiationDomain,
    role_index: int,
    model: str,
):
    my_utility = domain.utility_functions[role_index]
    if model == "simple":
        return SimpleOpponentStrategyModel(domain.offer_space, my_utility)
    if model == "regression":
        return RegressionOpponentStrategyModel(domain.offer_space, my_utility)
    if model == "tuned_1.5":
        return TunedSimpleOpponentStrategyModel(domain.offer_space, my_utility, concession_exponent=1.5)
    if model == "tuned_2.0":
        return TunedSimpleOpponentStrategyModel(domain.offer_space, my_utility, concession_exponent=2.0)
    if model == "tuned_2.5":
        return TunedSimpleOpponentStrategyModel(domain.offer_space, my_utility, concession_exponent=2.5)
    if model == "tuned_3.0":
        return TunedSimpleOpponentStrategyModel(domain.offer_space, my_utility, concession_exponent=3.0)
    if model == "tuned_1.0":
        return TunedSimpleOpponentStrategyModel(domain.offer_space, my_utility, concession_exponent=1.0)
    raise ValueError(
        "Unknown opponent strategy model. Use 'simple', 'regression', 'tuned_1.0', 'tuned_1.5', 'tuned_2.0', 'tuned_2.5' or 'tuned_3.0'."
    )

def make_random_agent(name: str = "RandomAgent") -> AgentConfig:
    def factory(domain: domains.NegotiationDomain, role_index: int):
        offer_space, utility_function, reservation_value = _agent_inputs(domain, role_index)
        return RandomAgent(offer_space, utility_function, reservation_value, role_index, name)

    return AgentConfig(
        name=name,
        factory=factory,
        parameters={"builder": "make_random_agent"},
    )


def make_micro_agent(name: str = "MiCROAgent") -> AgentConfig:
    def factory(domain: domains.NegotiationDomain, role_index: int):
        offer_space, utility_function, reservation_value = _agent_inputs(domain, role_index)
        return MiCROAgent(offer_space, utility_function, reservation_value, role_index, name)

    return AgentConfig(
        name=name,
        factory=factory,
        parameters={"builder": "make_micro_agent"},
    )


def make_micro_reproposing_agent(name: str = "MiCROAgentWithReproposing") -> AgentConfig:
    def factory(domain: domains.NegotiationDomain, role_index: int):
        offer_space, utility_function, reservation_value = _agent_inputs(domain, role_index)
        return MiCROAgentWithReproposing(
            offer_space,
            utility_function,
            reservation_value,
            role_index,
            name,
        )

    return AgentConfig(
        name=name,
        factory=factory,
        parameters={"builder": "make_micro_reproposing_agent"},
    )


def make_time_based_agent(
    name: str = "TimeBasedAgent",
    init_value: float = 1.0,
    target_value: float | None = None,
    concession_param: float = 0.5,
    opponent_utility_model: str = "dummy",
) -> AgentConfig:
    def factory(domain: domains.NegotiationDomain, role_index: int):
        offer_space, utility_function, reservation_value = _agent_inputs(domain, role_index)
        resolved_target_value = target_value if target_value is not None else reservation_value
        return TimeBasedAgent(
            offer_space,
            utility_function,
            reservation_value,
            role_index,
            _opponent_utility_model(domain, role_index, opponent_utility_model),
            init_value,
            resolved_target_value,
            concession_param,
            name,
        )

    return AgentConfig(
        name=name,
        factory=factory,
        parameters={
            "builder": "make_time_based_agent",
            "init_value": init_value,
            "target_value": target_value,
            "concession_param": concession_param,
            "opponent_utility_model": opponent_utility_model,
        },
    )


def make_balanced_time_based_agent(
    name: str = "BalancedTimeBasedAgent",
    init_value: float = 1.0,
    target_value: float | None = None,
    concession_param: float = 0.5,
    opponent_utility_model: str = "dummy",
) -> AgentConfig:
    def factory(domain: domains.NegotiationDomain, role_index: int):
        offer_space, utility_function, reservation_value = _agent_inputs(domain, role_index)
        resolved_target_value = target_value if target_value is not None else reservation_value
        return BalancedTimeBasedAgent(
            offer_space,
            utility_function,
            reservation_value,
            role_index,
            _opponent_utility_model(domain, role_index, opponent_utility_model),
            init_value,
            resolved_target_value,
            concession_param,
            name,
        )

    return AgentConfig(
        name=name,
        factory=factory,
        parameters={
            "builder": "make_balanced_time_based_agent",
            "init_value": init_value,
            "target_value": target_value,
            "concession_param": concession_param,
            "opponent_utility_model": opponent_utility_model,
        },
    )


def make_adaptive_agent(
    name: str = "AdaptiveAgent",
    init_value: float = 1.0,
    minimum_target_value: float | None = None,
    concession_param: float = 0.5,
    opponent_utility_model: str = "dummy",
    opponent_strategy_model: str = "simple",
) -> AgentConfig:
    def factory(domain: domains.NegotiationDomain, role_index: int):
        offer_space, utility_function, reservation_value = _agent_inputs(domain, role_index)
        resolved_min_target = (
            minimum_target_value if minimum_target_value is not None else reservation_value
        )
        return AdaptiveAgent(
            offer_space,
            utility_function,
            reservation_value,
            role_index,
            _opponent_utility_model(domain, role_index, opponent_utility_model),
            _opponent_strategy_model(domain, role_index, opponent_strategy_model),
            init_value,
            resolved_min_target,
            concession_param,
            name,
        )

    return AgentConfig(
        name=name,
        factory=factory,
        parameters={
            "builder": "make_adaptive_agent",
            "init_value": init_value,
            "minimum_target_value": minimum_target_value,
            "concession_param": concession_param,
            "opponent_utility_model": opponent_utility_model,
            "opponent_strategy_model": opponent_strategy_model,
        },
    )


def make_balanced_adaptive_agent(
    name: str = "BalancedAdaptiveAgent",
    init_value: float = 1.0,
    minimum_target_value: float | None = None,
    concession_param: float = 0.5,
    opponent_utility_model: str = "dummy",
    opponent_strategy_model: str = "simple",
) -> AgentConfig:
    def factory(domain: domains.NegotiationDomain, role_index: int):
        offer_space, utility_function, reservation_value = _agent_inputs(domain, role_index)
        resolved_min_target = (
            minimum_target_value if minimum_target_value is not None else reservation_value
        )
        return BalancedAdaptiveAgent(
            offer_space,
            utility_function,
            reservation_value,
            role_index,
            _opponent_utility_model(domain, role_index, opponent_utility_model),
            _opponent_strategy_model(domain, role_index, opponent_strategy_model),
            init_value,
            resolved_min_target,
            concession_param,
            name,
        )

    return AgentConfig(
        name=name,
        factory=factory,
        parameters={
            "builder": "make_balanced_adaptive_agent",
            "init_value": init_value,
            "minimum_target_value": minimum_target_value,
            "concession_param": concession_param,
            "opponent_utility_model": opponent_utility_model,
            "opponent_strategy_model": opponent_strategy_model,
        },
    )
