# Estructura de resultados del torneo

## 1) Estructura de carpetas (results/)
Cada ejecución crea (o reutiliza) una carpeta de run:

results/<nombre_torneo>/

Dentro se guardan:

CSV del torneo:
<nombre_torneo>.csv

CSVs de análisis:
<nombre_torneo> - agent_summary.csv
<nombre_torneo> - paired_t_test.csv
<nombre_torneo> - payoff_matrix.csv
<nombre_torneo> - nash_equilibria.csv
<nombre_torneo> - analysis_by_domain.csv

## 2) tournament_v2.py
run_tournament_v2(...) guarda en results/<run>/ y devuelve el Path.
Permite tournament_name y output_file.

## 3) analyze_tournament_v2.py
Acepta CSV o carpeta results/<run>/ y genera análisis separados.

## 4) results_utils.py
Centraliza rutas y naming.

## Uso rápido
Ejecutar torneo y luego análisis
```
from tournament_v2 import run_tournament_v2, build_default_agent_configs, domain_entry
import domains
from analyze_tournament_v2 import run_full_analysis
run_dir = run_tournament_v2(
    domain_list=[
        domain_entry(0, domains.get_example_domain(), strict=False),
        domain_entry(1, domains.load_domain_from_folder("Domains/Cinema Date"), strict=False),
    ],
    agent_configs=build_default_agent_configs(),
    num_repetitions=5,
    tournament_name="my_tournament_run"
)

run_full_analysis(run_dir)
```
O desde terminal
```
python analyze_tournament_v2.py "results\my_tournament_run"
```