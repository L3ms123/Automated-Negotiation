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


def average(numbers):
    if len(numbers) == 0:
        return 0.0
    return sum(numbers) / len(numbers)


def calculate_payoff_matrix(nego_results, domains, agents):
    """Calculate the payoff matrix for all agent pairs."""
    payoff_matrix = {}

    for agent_i in agents:
        for agent_j in agents:
            util_i_list = []
            util_j_list = []

            # Collect results from all domains
            for domain in domains:
                # agent_i as agent 1, agent_j as agent 2
                scenario_results = get_scenario_results(nego_results, domain, agent_i, agent_j)
                for result in scenario_results:
                    util_i_list.append(result.get_util(1))
                    util_j_list.append(result.get_util(2))

                # agent_j as agent 1, agent_i as agent 2
                scenario_results = get_scenario_results(nego_results, domain, agent_j, agent_i)
                for result in scenario_results:
                    util_i_list.append(result.get_util(2))
                    util_j_list.append(result.get_util(1))

            # Calculate averages
            avg_util_i = average(util_i_list)
            avg_util_j = average(util_j_list)

            payoff_matrix[(agent_i, agent_j)] = (avg_util_i, avg_util_j)

    return payoff_matrix


def find_symmetric_nash_equilibria(payoff_matrix, agents):
    """
    Identify symmetric Nash equilibria (A_i, A_i).
    
    A symmetric Nash equilibrium (A_i, A_i) occurs when:
    - Agent A_i playing against itself cannot improve by switching to any other agent A_j
    - i.e., for all j ≠ i: U(A_i, A_i) >= U(A_j, A_i)
    """
    nash_equilibria = []

    for agent_i in agents:
        # Get the payoff when agent_i plays against itself
        util_i_vs_i = payoff_matrix[(agent_i, agent_i)][0]  # U(A_i, A_i)
        
        is_nash_equilibrium = True
        
        # Check if agent_i can improve by switching to any other agent
        for agent_j in agents:
            if agent_j == agent_i:
                continue
            
            # Get the payoff if agent_i switches to agent_j while opponent stays as agent_i
            util_j_vs_i = payoff_matrix[(agent_j, agent_i)][0]  # U(A_j, A_i)
            
            # If switching to agent_j gives higher utility, then (A_i, A_i) is NOT a Nash equilibrium
            if util_j_vs_i > util_i_vs_i:
                is_nash_equilibrium = False
                break
        
        if is_nash_equilibrium:
            nash_equilibria.append(agent_i)

    return nash_equilibria


if __name__ == '__main__':
    # 1. Parse the results from the individual negotiations from the file
    nego_results = parse_file("test.csv")

    # 2. Obtain the names of all domains and agents
    domains = get_all_domains(nego_results)
    agents = get_all_agent_names(nego_results)

    print("=" * 80)
    print("SYMMETRIC NASH EQUILIBRIA ANALYSIS")
    print("=" * 80)
    print(f"\nDomains: {domains}")
    print(f"Agents: {agents}\n")

    # 3. Calculate payoff matrix
    payoff_matrix = calculate_payoff_matrix(nego_results, domains, agents)

    # 4. Print the payoff matrix
    print("Payoff Matrix (U_i, U_j) for each pair (agent_i, agent_j):")
    print("-" * 80)
    
    # Print header row
    header = " " * 20
    for agent_j in agents:
        header += f"{agent_j:<20}"
    print(header)
    print("-" * 80)

    # Print each row
    for agent_i in agents:
        row = f"{agent_i:<20}"
        for agent_j in agents:
            util_i, util_j = payoff_matrix[(agent_i, agent_j)]
            row += f"({util_i:.3f},{util_j:.3f})       "
        print(row)

    print("-" * 80)

    # 5. Find symmetric Nash equilibria
    nash_equilibria = find_symmetric_nash_equilibria(payoff_matrix, agents)

    print("\n" + "=" * 80)
    print("SYMMETRIC NASH EQUILIBRIA")
    print("=" * 80)

    if nash_equilibria:
        print(f"\nFound {len(nash_equilibria)} symmetric Nash equilibrium/ia:")
        for agent in nash_equilibria:
            util_i_vs_i = payoff_matrix[(agent, agent)][0]
            print(f"  - ({agent}, {agent}): U = {util_i_vs_i:.4f}")
            print(f"    Verification: No other agent can improve against {agent}")
            
            # Show comparison with other agents
            print(f"    Comparison:")
            for other_agent in agents:
                if other_agent != agent:
                    util_other_vs_i = payoff_matrix[(other_agent, agent)][0]
                    diff = util_i_vs_i - util_other_vs_i
                    print(f"      {agent}: {util_i_vs_i:.4f} vs {other_agent}: {util_other_vs_i:.4f} (diff: {diff:+.4f})")
            print()
    else:
        print("\nNo symmetric Nash equilibria found.")
        print("\nExplanation: For each agent (A_i, A_i), there exists at least one other agent")
        print("that would get a higher utility if it switched strategy while the opponent")
        print("remains as A_i.")

    print("=" * 80)
