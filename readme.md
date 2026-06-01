# Automated Negotiation Tournament 🏆🤝

Automated Negotiation Tournament is a Python framework for designing, testing, and comparing autonomous negotiation agents across generated multi-issue domains. It was built to evaluate how different concession strategies, opponent models, and bidding policies perform under controlled tournament conditions.

The project includes a reusable tournament engine, configurable agent builders, generated negotiation domains, statistical analysis tools, and saved experiment outputs for comparing agent performance.

## Highlights 

- Tournament runner for repeated bilateral negotiations across multiple domains.
- Agent implementations including random, time-based, MiCRO-style, reproposing, adaptive, and balanced adaptive strategies.
- Opponent modelling through frequency-based, improved frequency-based, regression, and tuned strategy predictors.
- Random multi-issue domain generation with configurable competitiveness and strictness constraints.
- Automated post-run analysis, including tournament scores, agreement rates, standard errors, paired t-tests, payoff matrices, symmetric Nash equilibrium checks, and per-domain analysis.
- Reproducible experiment folders under `results/`, including agent configurations and derived analysis CSV files.

## Latest Experiment 

The latest saved baseline run is:

```text
results/2026-05-31 22_34_40 baseline_v5/
```

Top-level summary from that run:

| Agent | Score | Agreement Rate | Std Err |
| --- | ---: | ---: | ---: |
| AdaptiveAgent_tuned3.0_frequencyImproved | 0.7308 | 94.44% | 0.0145 |
| AdaptiveAgent_tuned3.0 | 0.6836 | 96.81% | 0.0164 |
| BalancedAdaptiveAgent_tuned2.0_frequencyImproved | 0.6689 | 86.39% | 0.0177 |
| MiCROAgentWithReproposing | 0.5821 | 73.06% | 0.0192 |
| BalancedTimeBasedAgent | 0.5044 | 93.06% | 0.0152 |
| TimeBasedAgent | 0.4842 | 93.19% | 0.0167 |
| AdaptiveAgent_regression | 0.4159 | 62.64% | 0.0193 |

🏆 In this run, `AdaptiveAgent_tuned3.0_frequencyImproved` achieved the best tournament score and was also identified as a symmetric Nash equilibrium in self-play analysis.

## Project Structure

```text
.
|-- agents.py                         # Agent base class and negotiation strategies
|-- agent_builders.py                 # Reusable factories for configuring agents
|-- opponent_utility_models.py        # Opponent utility estimation models
|-- opponent_strategy_models.py       # Opponent behaviour prediction models
|-- domains.py                        # Domain, issue, offer space, and utility definitions
|-- domain_generator.py               # Random multi-issue domain generation
|-- domain_builders.py                # Helpers for generated and folder-based domains
|-- tournament_v2.py                  # Tournament engine and result writer
|-- run_tournament.py                 # Main editable experiment configuration
|-- analyze_tournament_v2.py          # Statistical analysis pipeline
|-- results_utils.py                  # Result path helpers
|-- visualizer.py                     # Optional domain visualization helper
|-- Domains/                          # Example hand-authored domains
`-- results/                          # Saved tournament runs and analysis outputs
```

## Getting Started

### 1. Create an environment

```bash
python -m venv .venv
```

Activate it:

```bash
# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

`scipy` is used for paired t-tests. `matplotlib` is only needed for the optional visualizer.

### 3. Run a tournament

Edit `run_tournament.py` to choose agents, domains, deadlines, repetitions, and run labels. Then execute:

```bash
python run_tournament.py
```

Each run creates a timestamped folder in `results/`.

## Configuring Experiments

### Agents

Agents are selected in `run_tournament.py` through `AGENT_CONFIGS`:

```python
AGENT_CONFIGS = [
    make_adaptive_agent(
        name="AdaptiveAgent_tuned3.0_frequencyImproved",
        init_value=1.0,
        minimum_target_value=0.45,
        concession_param=0.5,
        opponent_utility_model="frequency_improved",
        opponent_strategy_model="tuned_3.0",
    ),
    make_micro_reproposing_agent(name="MiCROAgentWithReproposing"),
    make_time_based_agent(name="TimeBasedAgent"),
]
```

Available builders include:

- `make_random_agent`
- `make_micro_agent`
- `make_micro_reproposing_agent`
- `make_time_based_agent`
- `make_balanced_time_based_agent`
- `make_adaptive_agent`
- `make_balanced_adaptive_agent`

### Domains

Domains are configured through `DOMAIN_LIST`:

```python
DOMAIN_LIST = [
    *build_generated_grid_domains(
        start_domain_id=0,
        num_domains=NUM_GENERATED_DOMAINS,
        seed=42,
        max_util_sums=[1.1, 1.25, 1.5, 1.75, 2.0],
        strict_values=[False, True],
    ),
    # load_folder_domain(domain_id=101, folder_path="Domains/Cinema Date"),
]
```

The generated grid makes it possible to test agents across domains with different levels of competitiveness and strictness.

## Result Files

Each run creates:

```text
results/<timestamp> <run_label>/
|-- <run_name>.csv
|-- <run_name> - agent_configs.csv
|-- <run_name> - agent_summary.csv
|-- <run_name> - paired_t_test.csv
|-- <run_name> - payoff_matrix.csv
|-- <run_name> - nash_equilibria.csv
`-- <run_name> - analysis_by_domain.csv
```

The most useful files for reviewing an experiment are:

- `agent_configs.csv`: exact agent builders and parameters used in the run.
- `agent_summary.csv`: score, utility on agreement, agreement rate, and standard error per agent.
- `paired_t_test.csv`: pairwise statistical comparison between agents.
- `payoff_matrix.csv`: average payoff against each opponent.
- `nash_equilibria.csv`: symmetric Nash equilibrium check.
- `analysis_by_domain.csv`: performance breakdown by domain.

## Re-running Analysis

Existing results can be re-analysed without rerunning the tournament:

```bash
python analyze_tournament_v2.py "results/2026-05-31 22_34_40 baseline_v5"
```

You can also pass the main tournament CSV directly.

## Extending the Framework

### Add a New Agent

1. Implement a class in `agents.py` that inherits from `Agent`.
2. Add a factory in `agent_builders.py`.
3. Register it in `AGENT_CONFIGS` inside `run_tournament.py`.

Minimal example:

```python
class MyAgent(Agent):
    def choose_action(self, current_time, received_offer):
        ...
```

### Add a New Opponent Model

Utility models live in `opponent_utility_models.py` and implement:

```python
class MyOpponentUtilityModel(OpponentUtilityModel):
    def update(self, received_offer, time):
        ...

    def get_approximate_utility_function(self):
        ...
```

Strategy models live in `opponent_strategy_models.py` and implement:

```python
class MyOpponentStrategyModel(OpponentStrategyModel):
    def update(self, received_offer, time):
        ...

    def predict(self, current_time, prediction_time):
        ...
```

After implementing a model, register it in `agent_builders.py` and reference it from an adaptive agent configuration.

## Notes

- `reservation_value` is defined by each domain, not by the agent.
- Generated domains assign reservation values in `domain_generator.py`.
- Folder-based domains read reservation values from their JSON files.
- `RUN_ANALYSIS = True` in `run_tournament.py` automatically generates all derived CSV analysis files after a tournament finishes.

## License

This project is licensed under the terms included in `LICENSE`.
