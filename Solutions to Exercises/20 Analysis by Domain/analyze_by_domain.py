import csv

class NegoResult:
    """Represents the outcome of a single negotiation."""

    def __init__(self, file_row):
        self.agent_1 = file_row[0]
        self.agent_2 = file_row[1]
        self.domain_name = file_row[2]

        if file_row[3] == "YES":
            self.agreement = True
        elif file_row[3] == "NO":
            self.agreement = True
        else:
            raise Exception("Error reading file. Unexpected value: " + file_row[3])

        self.util_1 = float(file_row[4])
        self.util_2 = float(file_row[5])

    def get_util(self, agent_index):
        if agent_index == 1:
            return self.util_1
        elif agent_index == 2:
            return self.util_2
        else:
            raise Exception("Illegal index: " + str(agent_index))


def parse_file(file_name):
    results = []
    with open(file_name, 'r') as csv_file:
        reader = csv.reader(csv_file, delimiter=';')
        row_counter = 0
        for row in reader:
            row_counter += 1
            if row_counter <= 2:
                continue
            result = NegoResult(row)
            results.append(result)
    return results


def get_all_agent_names(nego_results):
    agent_names = set()
    for result in nego_results:
        agent_names.add(result.agent_1)
        agent_names.add(result.agent_2)
    return sorted(list(agent_names))


def get_all_domains(nego_results):
    return sorted(list(set([result.domain_name for result in nego_results])))


def get_scenario_results(nego_results, domain_name, agent_1_name, agent_2_name):
    return [nr for nr in nego_results if nr.domain_name == domain_name and nr.agent_1 == agent_1_name and nr.agent_2 == agent_2_name]


def calculate_scores(scenario_results, agent_index):
    utilities = [nr.get_util(agent_index) for nr in scenario_results]
    utilities_on_agreement = [nr.get_util(agent_index) for nr in scenario_results if nr.agreement]
    av_util = average(utilities)
    av_util_on_agreement = average(utilities_on_agreement) if len(utilities_on_agreement) > 0 else 0
    agreement_rate = sum(1 for nr in scenario_results if nr.agreement) / len(scenario_results) if len(scenario_results) > 0 else 0
    return [av_util, av_util_on_agreement, agreement_rate]


def average(numbers):
    if len(numbers) == 0:
        return 0.0
    return sum(numbers) / len(numbers)


if __name__ == '__main__':
    # 1. Parse the results from the individual negotiations from the file
    nego_results = parse_file("test.csv")

    # 2. Obtain the names of all domains and agents
    domains = get_all_domains(nego_results)
    agents = get_all_agent_names(nego_results)

    print("=" * 80)
    print("ANALYSIS BY DOMAIN")
    print("=" * 80)
    print(f"\nDomains: {domains}")
    print(f"Agents: {agents}\n")

    # 3. For each domain, calculate agent scores
    for domain in domains:
        print("=" * 80)
        print(f"DOMAIN: {domain}")
        print("=" * 80)

        # Filter results for this domain only
        domain_results = [nr for nr in nego_results if nr.domain_name == domain]

        for agent in agents:
            av_util_per_scenario = []
            av_util_on_agreement_per_scenario = []
            agreement_rate_per_scenario = []

            # Loop over all opponents
            for opponent in agents:
                # agent as agent 1, opponent as agent 2
                scenario_results = get_scenario_results(domain_results, domain, agent, opponent)
                if len(scenario_results) > 0:
                    [av_util, av_util_on_agreement, agreement_rate] = calculate_scores(scenario_results, 1)
                    av_util_per_scenario.append(av_util)
                    av_util_on_agreement_per_scenario.append(av_util_on_agreement)
                    agreement_rate_per_scenario.append(agreement_rate)

                # opponent as agent 1, agent as agent 2
                scenario_results = get_scenario_results(domain_results, domain, opponent, agent)
                if len(scenario_results) > 0:
                    [av_util, av_util_on_agreement, agreement_rate] = calculate_scores(scenario_results, 2)
                    av_util_per_scenario.append(av_util)
                    av_util_on_agreement_per_scenario.append(av_util_on_agreement)
                    agreement_rate_per_scenario.append(agreement_rate)

            # Calculate averages over all scenarios for this domain
            if len(av_util_per_scenario) > 0:
                tournament_score = average(av_util_per_scenario)
                av_util_on_agreement = average(av_util_on_agreement_per_scenario)
                av_agreement_rate = average(agreement_rate_per_scenario)

                print(f"{agent:<20} {tournament_score:<15.4f} {av_util_on_agreement:<25.4f} {100*av_agreement_rate:<15.2f}%")

        print("-" * 80)

    # 4. Summary table across all domains
    print("\n" + "=" * 80)
    print("SUMMARY TABLE: AGENT PERFORMANCE BY DOMAIN")
    print("=" * 80)
    print(f"{'Agent':<20} {'Domain':<30} {'Score':<12} {'Util on Agr':<15} {'Agreement Rate':<15}")
    print("-" * 80)

    for domain in domains:
        domain_results = [nr for nr in nego_results if nr.domain_name == domain]
        for agent in agents:
            av_util_per_scenario = []
            av_util_on_agreement_per_scenario = []
            agreement_rate_per_scenario = []

            for opponent in agents:
                scenario_results = get_scenario_results(domain_results, domain, agent, opponent)
                if len(scenario_results) > 0:
                    [av_util, av_util_on_agreement, agreement_rate] = calculate_scores(scenario_results, 1)
                    av_util_per_scenario.append(av_util)
                    av_util_on_agreement_per_scenario.append(av_util_on_agreement)
                    agreement_rate_per_scenario.append(agreement_rate)

                scenario_results = get_scenario_results(domain_results, domain, opponent, agent)
                if len(scenario_results) > 0:
                    [av_util, av_util_on_agreement, agreement_rate] = calculate_scores(scenario_results, 2)
                    av_util_per_scenario.append(av_util)
                    av_util_on_agreement_per_scenario.append(av_util_on_agreement)
                    agreement_rate_per_scenario.append(agreement_rate)

            if len(av_util_per_scenario) > 0:
                tournament_score = average(av_util_per_scenario)
                av_util_on_agreement = average(av_util_on_agreement_per_scenario)
                av_agreement_rate = average(agreement_rate_per_scenario)

                print(f"{agent:<20} {domain:<30} {tournament_score:<12.4f} {av_util_on_agreement:<15.4f} {100*av_agreement_rate:<15.2f}%")

    print("=" * 80)

    # 5. Save to CSV
    output_file = "analysis_by_domain.csv"
    with open(output_file, 'w', newline='') as csvfile:
        writer = csv.writer(csvfile, delimiter=';')
        writer.writerow(["Agent", "Domain", "Score", "Util on Agreement", "Agreement Rate"])

        for domain in domains:
            domain_results = [nr for nr in nego_results if nr.domain_name == domain]
            for agent in agents:
                av_util_per_scenario = []
                av_util_on_agreement_per_scenario = []
                agreement_rate_per_scenario = []

                for opponent in agents:
                    scenario_results = get_scenario_results(domain_results, domain, agent, opponent)
                    if len(scenario_results) > 0:
                        [av_util, av_util_on_agreement, agreement_rate] = calculate_scores(scenario_results, 1)
                        av_util_per_scenario.append(av_util)
                        av_util_on_agreement_per_scenario.append(av_util_on_agreement)
                        agreement_rate_per_scenario.append(agreement_rate)

                    scenario_results = get_scenario_results(domain_results, domain, opponent, agent)
                    if len(scenario_results) > 0:
                        [av_util, av_util_on_agreement, agreement_rate] = calculate_scores(scenario_results, 2)
                        av_util_per_scenario.append(av_util)
                        av_util_on_agreement_per_scenario.append(av_util_on_agreement)
                        agreement_rate_per_scenario.append(agreement_rate)

                if len(av_util_per_scenario) > 0:
                    tournament_score = average(av_util_per_scenario)
                    av_util_on_agreement = average(av_util_on_agreement_per_scenario)
                    av_agreement_rate = average(agreement_rate_per_scenario)

                    writer.writerow([agent, domain, f"{tournament_score:.4f}", f"{av_util_on_agreement:.4f}", f"{100*av_agreement_rate:.2f}%"])

    print(f"\nResults saved to: {output_file}")
