"""
Analysis tools for tournament_v2 CSV output.

Combines exercises 15-20:
  15) Tournament scores
  16) Agreement rates and utility-under-agreement
  17) Standard error of tournament scores
  18) Paired t-test between agents (requires scipy)
  19) Payoff matrix and symmetric Nash equilibria
  20) Analysis by domain
"""

from __future__ import annotations

import argparse
import csv
import math
import sys
from dataclasses import dataclass
from pathlib import Path

from results_utils import analysis_csv_path, resolve_tournament_run

try:
    from scipy import stats
except ImportError:
    stats = None


@dataclass
class NegoResult:
    agent_1: str
    agent_2: str
    domain_id: int
    domain_name: str
    agreement: bool
    util_1: float
    util_2: float
    num_issues: int
    competitiveness: float
    strict: bool

    @property
    def scenario_key(self) -> tuple[int, str, str]:
        return (self.domain_id, self.agent_1, self.agent_2)

    def get_util(self, agent_index: int) -> float:
        if agent_index == 1:
            return self.util_1
        if agent_index == 2:
            return self.util_2
        raise ValueError(f"Illegal agent index: {agent_index}")


def _parse_competitiveness_strict(value: str) -> tuple[float, bool]:
    if ":" not in value:
        raise ValueError(f"Invalid competitiveness column: {value}")
    competitiveness_str, strict_str = value.rsplit(":", 1)
    strict = strict_str.strip().upper() == "YES"
    return float(competitiveness_str), strict


def parse_tournament_v2_csv(file_name: str | Path) -> list[NegoResult]:
    results: list[NegoResult] = []
    with open(file_name, encoding="utf-8") as csv_file:
        reader = csv.reader(csv_file, delimiter=";")
        for row_index, row in enumerate(reader, start=1):
            if row_index <= 2 or len(row) < 9:
                continue

            competitiveness, strict = _parse_competitiveness_strict(row[8])
            agreement_value = row[4].strip().upper()
            if agreement_value not in {"YES", "NO"}:
                raise ValueError(f"Unexpected Agreement? value: {row[4]}")

            results.append(
                NegoResult(
                    agent_1=row[0],
                    agent_2=row[1],
                    domain_id=int(row[2]),
                    domain_name=row[3],
                    agreement=agreement_value == "YES",
                    util_1=float(row[5]),
                    util_2=float(row[6]),
                    num_issues=int(row[7]),
                    competitiveness=competitiveness,
                    strict=strict,
                )
            )
    return results


def average(numbers: list[float]) -> float:
    if len(numbers) == 0:
        return 0.0
    return sum(numbers) / len(numbers)


def get_all_agent_names(nego_results: list[NegoResult]) -> list[str]:
    names = set()
    for result in nego_results:
        names.add(result.agent_1)
        names.add(result.agent_2)
    return sorted(names)


def get_all_domain_ids(nego_results: list[NegoResult]) -> list[int]:
    return sorted({result.domain_id for result in nego_results})


def get_domain_name(nego_results: list[NegoResult], domain_id: int) -> str:
    for result in nego_results:
        if result.domain_id == domain_id:
            return result.domain_name
    raise ValueError(f"Unknown domain id: {domain_id}")


def get_scenario_results(
    nego_results: list[NegoResult],
    domain_id: int,
    agent_1_name: str,
    agent_2_name: str,
) -> list[NegoResult]:
    return [
        nr
        for nr in nego_results
        if nr.domain_id == domain_id and nr.agent_1 == agent_1_name and nr.agent_2 == agent_2_name
    ]


def calculate_scenario_metrics(scenario_results: list[NegoResult], agent_index: int) -> tuple[float, float, float]:
    utilities = [nr.get_util(agent_index) for nr in scenario_results]
    utilities_on_agreement = [nr.get_util(agent_index) for nr in scenario_results if nr.agreement]
    av_util = average(utilities)
    av_util_on_agreement = average(utilities_on_agreement) if utilities_on_agreement else 0.0
    agreement_rate = sum(1 for nr in scenario_results if nr.agreement) / len(scenario_results)
    return av_util, av_util_on_agreement, agreement_rate


def collect_agent_scenario_means(
    nego_results: list[NegoResult],
    agent: str,
    domain_ids: list[int],
    opponents: list[str],
) -> tuple[list[float], list[float], list[float], list[float], list[float]]:
    av_util_per_scenario: list[float] = []
    av_util_on_agreement_per_scenario: list[float] = []
    agreement_rate_per_scenario: list[float] = []
    av_util_1_self_play: list[float] = []
    av_util_2_self_play: list[float] = []

    for domain_id in domain_ids:
        for opponent in opponents:
            scenario_results = get_scenario_results(nego_results, domain_id, agent, opponent)
            if scenario_results:
                av_util, av_util_on_agreement, agreement_rate = calculate_scenario_metrics(scenario_results, 1)
                av_util_per_scenario.append(av_util)
                av_util_on_agreement_per_scenario.append(av_util_on_agreement)
                agreement_rate_per_scenario.append(agreement_rate)
                if agent == opponent:
                    av_util_1_self_play.append(av_util)

            scenario_results = get_scenario_results(nego_results, domain_id, opponent, agent)
            if scenario_results:
                av_util, av_util_on_agreement, agreement_rate = calculate_scenario_metrics(scenario_results, 2)
                av_util_per_scenario.append(av_util)
                av_util_on_agreement_per_scenario.append(av_util_on_agreement)
                agreement_rate_per_scenario.append(agreement_rate)
                if agent == opponent:
                    av_util_2_self_play.append(av_util)

    return (
        av_util_per_scenario,
        av_util_on_agreement_per_scenario,
        agreement_rate_per_scenario,
        av_util_1_self_play,
        av_util_2_self_play,
    )


def calculate_standard_error(
    tournament_score: float,
    av_util_per_scenario: list[float],
    av_util_1_self_play: list[float],
    av_util_2_self_play: list[float],
    num_agents: int,
    num_domains: int,
) -> float:
    diffs = [tournament_score - mean for mean in av_util_per_scenario]
    sum_of_squares = sum(diff * diff for diff in diffs)
    for util_1, util_2 in zip(av_util_1_self_play, av_util_2_self_play):
        sum_of_squares += 2 * (tournament_score - util_1) * (tournament_score - util_2)

    k = 2 * num_agents * num_domains
    return math.sqrt(sum_of_squares / (k * (k - 1)))


def compute_agent_summaries(nego_results: list[NegoResult]) -> list[dict]:
    agents = get_all_agent_names(nego_results)
    domain_ids = get_all_domain_ids(nego_results)
    summaries: list[dict] = []

    for agent in agents:
        (
            av_util_per_scenario,
            av_util_on_agreement_per_scenario,
            agreement_rate_per_scenario,
            av_util_1_self_play,
            av_util_2_self_play,
        ) = collect_agent_scenario_means(nego_results, agent, domain_ids, agents)

        tournament_score = average(av_util_per_scenario)
        std_err = calculate_standard_error(
            tournament_score,
            av_util_per_scenario,
            av_util_1_self_play,
            av_util_2_self_play,
            len(agents),
            len(domain_ids),
        )
        summaries.append(
            {
                "agent": agent,
                "tournament_score": tournament_score,
                "std_err": std_err,
                "util_on_agreement": average(av_util_on_agreement_per_scenario),
                "agreement_rate": average(agreement_rate_per_scenario),
                "scenario_means": av_util_per_scenario,
                "self_play_1": av_util_1_self_play,
                "self_play_2": av_util_2_self_play,
            }
        )

    summaries.sort(key=lambda item: item["tournament_score"], reverse=True)
    return summaries


def run_paired_t_test(
    nego_results: list[NegoResult],
    high_agent: str,
    low_agent: str,
) -> float:
    if stats is None:
        raise RuntimeError("scipy is required for the paired t-test. Install it with: pip install scipy")

    domain_ids = get_all_domain_ids(nego_results)
    opponents = get_all_agent_names(nego_results)
    opponents = [name for name in opponents if name not in {high_agent, low_agent}]

    data: list[float] = []
    self_play_data_1: list[float] = []
    self_play_data_2: list[float] = []

    for domain_id in domain_ids:
        for opponent in opponents:
            high_results = get_scenario_results(nego_results, domain_id, high_agent, opponent)
            low_results = get_scenario_results(nego_results, domain_id, low_agent, opponent)
            if high_results and low_results:
                data.append(
                    calculate_scenario_metrics(high_results, 1)[0]
                    - calculate_scenario_metrics(low_results, 1)[0]
                )

            high_results = get_scenario_results(nego_results, domain_id, opponent, high_agent)
            low_results = get_scenario_results(nego_results, domain_id, opponent, low_agent)
            if high_results and low_results:
                data.append(
                    calculate_scenario_metrics(high_results, 2)[0]
                    - calculate_scenario_metrics(low_results, 2)[0]
                )

    for domain_id in domain_ids:
        high_vs_low = get_scenario_results(nego_results, domain_id, high_agent, low_agent)
        if high_vs_low:
            data.append(
                calculate_scenario_metrics(high_vs_low, 1)[0] - calculate_scenario_metrics(high_vs_low, 2)[0]
            )

        low_vs_high = get_scenario_results(nego_results, domain_id, low_agent, high_agent)
        if low_vs_high:
            data.append(
                calculate_scenario_metrics(low_vs_high, 2)[0] - calculate_scenario_metrics(low_vs_high, 1)[0]
            )

    for domain_id in domain_ids:
        high_self = get_scenario_results(nego_results, domain_id, high_agent, high_agent)
        low_self = get_scenario_results(nego_results, domain_id, low_agent, low_agent)
        if not high_self or not low_self:
            continue

        diff_1 = calculate_scenario_metrics(high_self, 1)[0] - calculate_scenario_metrics(low_self, 1)[0]
        diff_2 = calculate_scenario_metrics(high_self, 2)[0] - calculate_scenario_metrics(low_self, 2)[0]
        data.append(diff_1)
        data.append(diff_2)
        self_play_data_1.append(diff_1)
        self_play_data_2.append(diff_2)

    if len(data) == 0:
        raise ValueError(f"Not enough paired data to compare '{high_agent}' and '{low_agent}'.")

    mean_diff = average(data)
    if mean_diff < 0:
        raise ValueError(
            f"'{high_agent}' should score higher than '{low_agent}', but mean difference is {mean_diff:.4f}"
        )

    num_domains = len(domain_ids)
    num_agents = len(opponents) + 2
    k = 2 * num_domains * num_agents

    sum_of_square_diffs = sum((value - mean_diff) ** 2 for value in data)
    sum_of_covariance_terms = sum(
        (mean_diff - value_1) * (mean_diff - value_2)
        for value_1, value_2 in zip(self_play_data_1, self_play_data_2)
    )
    variance = (sum_of_square_diffs + 2 * sum_of_covariance_terms) / (k * (k - 1))
    standard_error = math.sqrt(variance)
    if standard_error == 0:
        raise ZeroDivisionError("Standard error is zero; cannot compute t-statistic.")
    t_statistic = mean_diff / standard_error
    return float(1 - stats.t.cdf(t_statistic, k - 1))


def calculate_payoff_matrix(
    nego_results: list[NegoResult],
    domain_ids: list[int],
    agents: list[str],
) -> dict[tuple[str, str], tuple[float, float]]:
    payoff_matrix: dict[tuple[str, str], tuple[float, float]] = {}

    for agent_i in agents:
        for agent_j in agents:
            util_i_list: list[float] = []
            util_j_list: list[float] = []

            for domain_id in domain_ids:
                scenario_results = get_scenario_results(nego_results, domain_id, agent_i, agent_j)
                for result in scenario_results:
                    util_i_list.append(result.get_util(1))
                    util_j_list.append(result.get_util(2))

                scenario_results = get_scenario_results(nego_results, domain_id, agent_j, agent_i)
                for result in scenario_results:
                    util_i_list.append(result.get_util(2))
                    util_j_list.append(result.get_util(1))

            payoff_matrix[(agent_i, agent_j)] = (average(util_i_list), average(util_j_list))

    return payoff_matrix


def find_symmetric_nash_equilibria(
    payoff_matrix: dict[tuple[str, str], tuple[float, float]],
    agents: list[str],
) -> list[str]:
    equilibria: list[str] = []
    for agent_i in agents:
        util_i_vs_i = payoff_matrix[(agent_i, agent_i)][0]
        is_equilibrium = True
        for agent_j in agents:
            if agent_j == agent_i:
                continue
            if payoff_matrix[(agent_j, agent_i)][0] > util_i_vs_i:
                is_equilibrium = False
                break
        if is_equilibrium:
            equilibria.append(agent_i)
    return equilibria


def _section(title: str) -> None:
    print()
    print("=" * 88)
    print(f" {title}")
    print("=" * 88)


def _write_csv(path: Path, rows: list[list]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile, delimiter=";")
        for row in rows:
            writer.writerow(row)
    return path


def save_agent_summary_csv(summaries: list[dict], run_dir: Path, tournament_name: str) -> Path:
    rows = [["Agent", "Score", "Util on Agreement", "Agreement Rate", "Std Err"]]
    for item in summaries:
        rows.append(
            [
                item["agent"],
                f"{item['tournament_score']:.4f}",
                f"{item['util_on_agreement']:.4f}",
                f"{100 * item['agreement_rate']:.2f}%",
                f"{item['std_err']:.4f}",
            ]
        )
    return _write_csv(analysis_csv_path(run_dir, tournament_name, "agent_summary"), rows)


def save_paired_t_test_csv(
    nego_results: list[NegoResult],
    summaries: list[dict],
    run_dir: Path,
    tournament_name: str,
) -> Path:
    rows = [["High agent", "Low agent", "p-value", "Note"]]
    if stats is None:
        rows.append(["", "", "", "scipy is not installed"])
        return _write_csv(analysis_csv_path(run_dir, tournament_name, "paired_t_test"), rows)

    for index, high_item in enumerate(summaries):
        for low_item in summaries[index + 1 :]:
            try:
                p_value = run_paired_t_test(nego_results, high_item["agent"], low_item["agent"])
                rows.append([high_item["agent"], low_item["agent"], f"{p_value:.6f}", ""])
            except (ValueError, ZeroDivisionError) as error:
                rows.append([high_item["agent"], low_item["agent"], "n/a", str(error)])

    return _write_csv(analysis_csv_path(run_dir, tournament_name, "paired_t_test"), rows)


def save_payoff_matrix_csv(
    payoff_matrix: dict[tuple[str, str], tuple[float, float]],
    agents: list[str],
    run_dir: Path,
    tournament_name: str,
) -> Path:
    rows = [[""] + agents]
    for agent_i in agents:
        row = [agent_i]
        for agent_j in agents:
            util_i, util_j = payoff_matrix[(agent_i, agent_j)]
            row.append(f"({util_i:.3f},{util_j:.3f})")
        rows.append(row)
    return _write_csv(analysis_csv_path(run_dir, tournament_name, "payoff_matrix"), rows)


def save_nash_equilibria_csv(
    equilibria: list[str],
    payoff_matrix: dict[tuple[str, str], tuple[float, float]],
    run_dir: Path,
    tournament_name: str,
) -> Path:
    rows = [["Agent", "Self-play utility", "Is symmetric Nash equilibrium"]]
    agents = sorted({agent for pair in payoff_matrix for agent in pair})
    equilibrium_set = set(equilibria)
    for agent in agents:
        rows.append(
            [
                agent,
                f"{payoff_matrix[(agent, agent)][0]:.4f}",
                "YES" if agent in equilibrium_set else "NO",
            ]
        )
    return _write_csv(analysis_csv_path(run_dir, tournament_name, "nash_equilibria"), rows)


def save_analysis_by_domain_csv(
    nego_results: list[NegoResult],
    agents: list[str],
    run_dir: Path,
    tournament_name: str,
) -> Path:
    rows = [
        [
            "Agent",
            "Domain ID",
            "Domain",
            "Score",
            "Util on Agreement",
            "Agreement Rate",
            "num_issues",
            "competitiveness",
            "strict",
        ]
    ]
    for domain_id in get_all_domain_ids(nego_results):
        domain_name = get_domain_name(nego_results, domain_id)
        sample = next(nr for nr in nego_results if nr.domain_id == domain_id)
        for agent in agents:
            (
                av_util_per_scenario,
                av_util_on_agreement_per_scenario,
                agreement_rate_per_scenario,
                _,
                _,
            ) = collect_agent_scenario_means(nego_results, agent, [domain_id], agents)
            if not av_util_per_scenario:
                continue
            rows.append(
                [
                    agent,
                    domain_id,
                    domain_name,
                    f"{average(av_util_per_scenario):.4f}",
                    f"{average(av_util_on_agreement_per_scenario):.4f}",
                    f"{100 * average(agreement_rate_per_scenario):.2f}%",
                    sample.num_issues,
                    f"{sample.competitiveness:.4f}",
                    "YES" if sample.strict else "NO",
                ]
            )
    return _write_csv(analysis_csv_path(run_dir, tournament_name, "analysis_by_domain"), rows)


def print_agent_summary_table(summaries: list[dict]) -> None:
    _section("AGENT SUMMARY")
    print(
        f"{'Agent':<24} {'Score':>10} {'Util on Agr':>14} {'Agreement %':>14} {'Std Err':>12}"
    )
    print("-" * 78)
    for item in summaries:
        print(
            f"{item['agent']:<24} {item['tournament_score']:>10.4f} "
            f"{item['util_on_agreement']:>14.4f} {100 * item['agreement_rate']:>13.2f}% "
            f"{item['std_err']:>12.4f}"
        )


def print_paired_t_tests(nego_results: list[NegoResult], summaries: list[dict]) -> None:
    _section("PAIRED T-TEST (p-values)")
    if stats is None:
        print(" scipy is not installed. Skipping paired t-test.")
        return

    print(f"{'High agent':<20} {'Low agent':<20} {'p-value':>12}")
    print("-" * 56)
    for index, high_item in enumerate(summaries):
        for low_item in summaries[index + 1 :]:
            try:
                p_value = run_paired_t_test(nego_results, high_item["agent"], low_item["agent"])
            except (ValueError, ZeroDivisionError) as error:
                print(f"{high_item['agent']:<20} {low_item['agent']:<20} {'n/a':>12}  ({error})")
                continue
            print(f"{high_item['agent']:<20} {low_item['agent']:<20} {p_value:>12.6f}")


def print_payoff_matrix_and_nash(
    agents: list[str],
    payoff_matrix: dict[tuple[str, str], tuple[float, float]],
    equilibria: list[str],
) -> None:
    _section("PAYOFF MATRIX AND SYMMETRIC NASH EQUILIBRIA")

    header = f"{'':<20}" + "".join(f"{agent:<20}" for agent in agents)
    print(header)
    print("-" * (20 * (len(agents) + 1)))
    for agent_i in agents:
        row = f"{agent_i:<20}"
        for agent_j in agents:
            util_i, util_j = payoff_matrix[(agent_i, agent_j)]
            row += f"({util_i:.3f},{util_j:.3f})".ljust(20)
        print(row)

    print()
    if equilibria:
        print("Symmetric Nash equilibria:")
        for agent in equilibria:
            print(f"  - ({agent}, {agent}) with U = {payoff_matrix[(agent, agent)][0]:.4f}")
    else:
        print("No symmetric Nash equilibria found.")


def print_analysis_by_domain(nego_results: list[NegoResult], agents: list[str]) -> None:
    _section("ANALYSIS BY DOMAIN")
    domain_ids = get_all_domain_ids(nego_results)

    for domain_id in domain_ids:
        domain_name = get_domain_name(nego_results, domain_id)
        sample = next(nr for nr in nego_results if nr.domain_id == domain_id)
        print()
        print(
            f"Domain [{domain_id}] {domain_name} | "
            f"Issues: {sample.num_issues} | "
            f"Competitiveness: {sample.competitiveness:.4f} | "
            f"Strict: {'yes' if sample.strict else 'no'}"
        )
        print(f"{'Agent':<24} {'Score':>10} {'Util on Agr':>14} {'Agreement %':>14}")
        print("-" * 66)

        for agent in agents:
            (
                av_util_per_scenario,
                av_util_on_agreement_per_scenario,
                agreement_rate_per_scenario,
                _,
                _,
            ) = collect_agent_scenario_means(nego_results, agent, [domain_id], agents)
            if not av_util_per_scenario:
                continue

            tournament_score = average(av_util_per_scenario)
            util_on_agreement = average(av_util_on_agreement_per_scenario)
            agreement_rate = average(agreement_rate_per_scenario)
            print(
                f"{agent:<24} {tournament_score:>10.4f} "
                f"{util_on_agreement:>14.4f} {100 * agreement_rate:>13.2f}%"
            )


def run_full_analysis(csv_file: str | Path) -> dict[str, Path]:
    run_dir, csv_path, tournament_name = resolve_tournament_run(csv_file)
    nego_results = parse_tournament_v2_csv(csv_path)

    if len(nego_results) == 0:
        raise ValueError(f"No negotiation rows found in {csv_path}")

    agents = get_all_agent_names(nego_results)
    summaries = compute_agent_summaries(nego_results)
    domain_ids = get_all_domain_ids(nego_results)
    payoff_matrix = calculate_payoff_matrix(nego_results, domain_ids, agents)
    equilibria = find_symmetric_nash_equilibria(payoff_matrix, agents)

    _section("TOURNAMENT V2 ANALYSIS")
    print(f" Run directory: {run_dir}")
    print(f" Tournament CSV: {csv_path}")
    print(f" Negotiations parsed: {len(nego_results)}")
    print(f" Agents: {', '.join(agents)}")
    print(
        " Domains: "
        + ", ".join(
            f"[{domain_id}] {get_domain_name(nego_results, domain_id)}"
            for domain_id in domain_ids
        )
    )

    print_agent_summary_table(summaries)
    print_paired_t_tests(nego_results, summaries)
    print_payoff_matrix_and_nash(agents, payoff_matrix, equilibria)
    print_analysis_by_domain(nego_results, agents)

    saved_files = {
        "agent_summary": save_agent_summary_csv(summaries, run_dir, tournament_name),
        "paired_t_test": save_paired_t_test_csv(nego_results, summaries, run_dir, tournament_name),
        "payoff_matrix": save_payoff_matrix_csv(payoff_matrix, agents, run_dir, tournament_name),
        "nash_equilibria": save_nash_equilibria_csv(equilibria, payoff_matrix, run_dir, tournament_name),
        "analysis_by_domain": save_analysis_by_domain_csv(nego_results, agents, run_dir, tournament_name),
    }

    print()
    print("=" * 88)
    print(" Analysis finished.")
    print(" Saved files:")
    for label, path in saved_files.items():
        print(f"  - {label}: {path}")
    print("=" * 88)
    return saved_files


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze tournament_v2 results. Pass a run directory or tournament CSV under results/."
    )
    parser.add_argument(
        "tournament_path",
        nargs="?",
        default=None,
        help="Path to results/<tournament_name>/ or its tournament CSV",
    )
    args = parser.parse_args()

    if args.tournament_path is None:
        parser.print_help()
        sys.exit(1)

    run_full_analysis(args.tournament_path)


if __name__ == "__main__":
    main()
