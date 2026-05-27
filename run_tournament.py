from datetime import datetime

from build_domain_set import build_domain_set
from tournament_v2 import run_tournament_v2, build_default_agent_configs
from analyze_tournament_v2 import run_full_analysis

RUN_LABEL = "grid_run_v1"

# Step 1: generate the domains (in memory only)
domain_set = build_domain_set(per_cell=3, seed=42)

# Step 2: run the tournament (this writes the raw CSV)
timestamp = datetime.now().strftime("%Y-%m-%d %H_%M_%S")
tournament_name = f"{timestamp} {RUN_LABEL}"

run_dir = run_tournament_v2(
    domain_list=domain_set,
    agent_configs=build_default_agent_configs(),
    num_repetitions=5,
    tournament_name=tournament_name,
)

# Step 3: analyze the results (this writes the analysis CSVs)
run_full_analysis(run_dir)
