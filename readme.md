# Negotiation tournament

## Run tournament

Edita `run_tournament.py` y ejecuta:

```bash
python run_tournament.py
```

Ese archivo es la configuracion principal del experimento. No hace falta tocar
`tournament_v2.py` para cambiar agentes o dominios.

## Configurar agentes

En `run_tournament.py`, edita la lista `AGENT_CONFIGS`:

```python
AGENT_CONFIGS = [
    # make_adaptive_agent(
        name="AdaptiveAgent",
        init_value=1.0,
        minimum_target_value=None,
        concession_param=0.5,
        opponent_utility_model="dummy",
        opponent_strategy_model="simple",
    ),
    make_time_based_agent(
        name="Boulware",
        concession_param=0.2,
    ),
    make_micro_agent(name="MiCROAgent"),
]
```

Puedes comentar agentes, duplicarlos con nombres distintos, o cambiar sus
parametros directamente en esa lista.

Los builders viven en `agent_builders.py`. Si creas un agente o estrategia
nueva, anade ahi su builder y luego usalo desde `AGENT_CONFIGS`.

Builders disponibles:

- `make_random_agent`
- `make_micro_agent`
- `make_micro_reproposing_agent`
- `make_time_based_agent`
- `make_balanced_time_based_agent`
- `make_adaptive_agent`
- `make_balanced_adaptive_agent`

## Anadir agentes y estrategias

### 1. Anadir un agente nuevo

Define la clase en `agents.py`. Un agente debe heredar de `Agent` e implementar
su comportamiento, normalmente sobrescribiendo `choose_action` o los metodos de
estrategia que ya usan otros agentes.

Ejemplo minimo:

```python
class MyAgent(Agent):
    def __init__(self, offer_space, utility_function, reservation_value, agent_index, agent_name="MyAgent"):
        super().__init__(offer_space, utility_function, reservation_value, agent_index, agent_name)

    def choose_action(self, current_time, received_offer):
        # devolver una oferta o aceptar segun la interfaz usada por Agent
        ...
```

Despues crea un builder en `agent_builders.py`:

```python
from agents import MyAgent


def make_my_agent(name: str = "MyAgent") -> AgentConfig:
    def factory(domain: domains.NegotiationDomain, role_index: int):
        offer_space, utility_function, reservation_value = _agent_inputs(domain, role_index)
        return MyAgent(offer_space, utility_function, reservation_value, role_index, name)

    return AgentConfig(
        name=name,
        factory=factory,
        parameters={"builder": "make_my_agent"},
    )
```

Finalmente importalo y usalo en `run_tournament.py`:

```python
from agent_builders import make_my_agent

AGENT_CONFIGS = [
    make_my_agent(name="MyAgent"),
]
```

### 2. Anadir una estrategia de agente

Si la estrategia es una variante de un agente existente, normalmente basta con
crear una subclase en `agents.py` y cambiar solo el metodo relevante. Por
ejemplo, `BalancedTimeBasedAgent` hereda de `TimeBasedAgent` y cambia la
estrategia de bidding.

Despues exponla con un builder propio en `agent_builders.py`, igual que con un
agente nuevo. Guarda sus parametros en `parameters` para que aparezcan en:

```text
<nombre_torneo> - agent_configs.csv
```

### 3. Anadir un modelo de utilidad del oponente

Los modelos de utilidad del oponente viven en `opponent_utility_models.py`.
Deben implementar la interfaz de `OpponentUtilityModel`:

```python
class MyOpponentUtilityModel(OpponentUtilityModel):
    def update(self, received_offer, time):
        ...

    def get_approximate_utility_function(self):
        ...
```

Luego registralo en `_opponent_utility_model` dentro de `agent_builders.py`:

```python
if model == "my_model":
    return MyOpponentUtilityModel(domain.offer_space)
```

Y usalo desde `run_tournament.py`:

```python
make_adaptive_agent(
    name="AdaptiveMyModel",
    opponent_utility_model="my_model",
)
```

### 4. Anadir una estrategia/modelo del oponente

Los modelos de estrategia del oponente viven en `opponent_strategy_models.py`.
Deben implementar `OpponentStrategyModel`:

```python
class MyOpponentStrategyModel(OpponentStrategyModel):
    def update(self, received_offer, time):
        ...

    def predict(self, current_time, prediction_time):
        ...
```

Luego registralo en `_opponent_strategy_model` dentro de `agent_builders.py`:

```python
if model == "my_strategy":
    return MyOpponentStrategyModel(domain.offer_space, domain.utility_functions[role_index])
```

Y usalo desde `run_tournament.py`:

```python
make_adaptive_agent(
    name="AdaptiveMyStrategy",
    opponent_strategy_model="my_strategy",
)
```

### 5. Reservation value

El `reservation_value` no se define en el agente. Sale del dominio:

```python
domain.reservation_values[role_index]
```

En dominios generados, se crea en `domain_generator.py` como valor aleatorio
entre `0` y `0.4`. En dominios cargados desde carpeta, viene de los JSON del
dominio.

## Configurar dominios

En `run_tournament.py`, edita la lista `DOMAIN_LIST`:

```python
DOMAIN_LIST = [
    *build_generated_grid_domains(
        start_domain_id=0,
        num_domains=NUM_GENERATED_DOMAINS,
        seed=42,
        max_util_sums=[1.1, 1.25, 1.5, 1.75, 2.0],
        strict_values=[False, True],
    ),
    # make_example_domain(domain_id=100),
    # load_folder_domain(domain_id=101, folder_path="Domains/Cinema Date"),
]
```

Los builders viven en `domain_builders.py`. Si creas otra forma de cargar o
generar dominios, anadela ahi y luego usala desde `DOMAIN_LIST`.

Builders disponibles:

- `make_example_domain`
- `load_folder_domain`
- `build_generated_domains`
- `build_generated_grid_domains`

Los dominios generados usan `max_attempts` para reintentar si una combinacion
aleatoria no puede satisfacer las restricciones del generador.

El numero de dominios del grid se controla con:

```python
NUM_GENERATED_DOMAINS = 30
```

Con la configuracion por defecto, antes salian 30 dominios porque se generaban
`5 max_util_sums * 2 strict_values * 3 per_cell`.

## Estructura de resultados

Cada ejecucion crea una carpeta:

```text
results/<nombre_torneo>/
```

Dentro se guardan:

```text
<nombre_torneo>.csv
<nombre_torneo> - agent_configs.csv
<nombre_torneo> - agent_summary.csv
<nombre_torneo> - paired_t_test.csv
<nombre_torneo> - payoff_matrix.csv
<nombre_torneo> - nash_equilibria.csv
<nombre_torneo> - analysis_by_domain.csv
```

`<nombre_torneo> - agent_configs.csv` guarda los agentes usados en el run y los
parametros configurados en `AGENT_CONFIGS`.

## Analizar un run existente

Puedes volver a generar los CSVs de analisis pasando la carpeta del run:

```bash
python analyze_tournament_v2.py "results/my_tournament_run"
```

Tambien puedes pasar directamente el CSV principal del torneo.

## Archivos principales

- `run_tournament.py`: configuracion editable y punto de entrada.
- `agent_builders.py`: builders reutilizables de agentes y estrategias.
- `domain_builders.py`: builders reutilizables de dominios.
- `tournament_v2.py`: motor del torneo y escritura de resultados.
- `analyze_tournament_v2.py`: analisis estadistico y CSVs derivados.
- `results_utils.py`: rutas y nombres de archivos de resultados.
