from abc import abstractmethod
import random

from domains import EvaluationFunction, LinearUtilityFunction, OfferSpace


class OpponentUtilityModel:

    """ Abstract base class for any algorithm to estimate the opponent's utility function. """

    @abstractmethod
    def update(self, received_offer, time:float) -> None:
        pass


    @abstractmethod
    def get_approximate_utility_function(self) -> LinearUtilityFunction:
        pass




class DummyOpponentUtilityModel(OpponentUtilityModel):

    """
    This is a 'fake' opponent modeling algorithm that you can use if you haven't implemented any real opponent modeling algorithm yet.
    It is fake in the sense that it requires the true utility function of the opponent as input, and returns an approximation of that utility function.
    
    Of course, in a real negotiation you wouldn't have access to the opponent's utility function, and even if you did have access to it, then you wouldn't
    need any opponent modeling algorithm in the first place.

    Therefore, this opponent model can only be used as a simulation of a real opponent model.
    """
    

    def __init__(self, offer_space:OfferSpace, true_opponent_utility_function:LinearUtilityFunction):
        
        APROXIMATION_ACCURACY = 0.10

        num_issues = len(true_opponent_utility_function.weights)
        
        # To get the approximated weights, multiply the true weights of the opponent with a random value between 0.90 and 1.10
        
        approx_weights = []
        for i in range(num_issues):

            r = random.uniform(1-APROXIMATION_ACCURACY, 1+APROXIMATION_ACCURACY)
            approx_weights.append(r * true_opponent_utility_function.weights[i])


        # To get the approximated evaluation functions, for each issue, multiply the true evaluations of every option with a random value between 0.90 and 1.10
       
        approx_evaluation_functions = []
        for i in range(num_issues):
        
            issue = offer_space.issues[i]
            true_eval_function = true_opponent_utility_function.evaluation_functions[i]

            approx_evaluations = []

            for j in range(len(issue.options)):

                option = issue.options[j]

                r = random.uniform(1-APROXIMATION_ACCURACY, 1+APROXIMATION_ACCURACY)
                approx_evaluations.append(r * true_eval_function.get_evaluation(option))

            approx_evaluation_functions.append(EvaluationFunction(issue, approx_evaluations))


        self.approximate_utility_function = LinearUtilityFunction(approx_weights, approx_evaluation_functions)

        

    def get_approximate_utility_function(self):
        """Returns a utility function that is an approximation of the opponent's utility function."""
        return self.approximate_utility_function

    def update(self, received_offer, time):
        # This dummy opponent model doesn't need to be updated.
        pass


class FrequencyAnalysis(OpponentUtilityModel):

    """
    Frequency-based opponent utility model that estimates the opponent's utility function
    by analyzing the frequency of options in the opponent's proposals.
    """

    def __init__(self, offer_space: OfferSpace):

        self.offer_space = offer_space
        self.num_issues = len(offer_space.issues)

        self.approximate_utility_function = None
        self.num_received_proposals = 0

        ## Create a table that will store, for every issue I_j and every option o, the number of times the opponent has proposed an offer
        ## containing that option.
        ##
        ## Of course, initially this table will just contain zeros.
        self.freq_table = []
        for i in range(self.num_issues):

            # create a table row to represent Issue i.
            table_row = []

            # Fill the row with just zeros. A zero for each option.
            for o in offer_space.issues[i].options:
                table_row.append(0)

            # Add the row to the table.
            self.freq_table.append(table_row)


    def update(self, received_offer, time:float) -> None:

        """ This method should be called every time we receive a new proposal."""

        # Update the number of received proposals.
        self.num_received_proposals += 1

        # update the frequency table.
        for i in range(self.num_issues):
            issue = self.offer_space.issues[i]

            for o in range(len(issue.options)):
                option = issue.options[o]

                if received_offer[i] == option:
                    self.freq_table[i][o] = self.freq_table[i][o] + 1


        ## Now, use the frequency table to create a new approximation of the opponent's utility function.


        # First, estimate the weights of the opponent's utility function.
        approx_weights = []

        for i in range(self.num_issues):
            issue = self.offer_space.issues[i]

            # For Issue i, determine which how often the most proposed option has been proposed.
            max_freq = 0
            for o in range(len(issue.options)):
                max_freq = max(max_freq, self.freq_table[i][o])

            approx_weights.append(max_freq / self.num_received_proposals)


        # Next, estimate the opponent's evaluation functions.
        approx_evaluation_functions = []
        for i in range(self.num_issues):
            issue = self.offer_space.issues[i]

            approx_evaluations = []

            for o in range(len(issue.options)):
                approx_evaluations.append(self.freq_table[i][o] / self.num_received_proposals)

            approx_evaluation_functions.append(EvaluationFunction(issue, approx_evaluations))


        #TODO: optionally, we could add some more code here to ensure the approximate utility function is normalized.

        self.approximate_utility_function = LinearUtilityFunction(approx_weights, approx_evaluation_functions)


    def get_approximate_utility_function(self) -> LinearUtilityFunction|None:
        """Returns None if we have not received any proposals yet."""
        return self.approximate_utility_function


class ImprovedFrequencyAnalysis(FrequencyAnalysis):

    """
    Improved frequency-based opponent utility model. It keeps the same idea as
    FrequencyAnalysis (learn the opponent's preferences from how often they propose
    each option) but makes two refinements:

      1. Each option is scored as freq[option] / (highest freq in that issue)

      2. Each time the opponent keeps the same value for an issue between two consecutive
         offers, that issue's weight is increased
    """

    def __init__(self, offer_space: OfferSpace):
        super().__init__(offer_space)

        # Importance score per issue (stability heuristic). Start at 1 so that,
        # before any evidence, all issues are weighted equally rather than zero.
        self.issue_weight_scores = [1.0] * self.num_issues

        # The previous offer received, used to detect issues whose value stayed the same.
        self.previous_offer = None

    def update(self, received_offer, time: float) -> None:

        self.num_received_proposals += 1

        # Update the frequency table (same as the parent).
        for i in range(self.num_issues):
            issue = self.offer_space.issues[i]
            for o in range(len(issue.options)):
                if received_offer[i] == issue.options[o]:
                    self.freq_table[i][o] += 1

        # Reward issues whose value did not change
        # between the previous offer and this one.
        if self.previous_offer is not None:
            for i in range(self.num_issues):
                if received_offer[i] == self.previous_offer[i]:
                    self.issue_weight_scores[i] += 1
        self.previous_offer = received_offer

        # Rebuild the approximate utility function.
        self.approximate_utility_function = self._build_utility_function()

    def _build_utility_function(self) -> LinearUtilityFunction:

        # Per-issue normalised evaluations: the favourite option of each issue -> 1.0.
        approx_evaluation_functions = []
        for i in range(self.num_issues):
            issue = self.offer_space.issues[i]

            max_freq = max(self.freq_table[i])
            if max_freq == 0:
                max_freq = 1  # no proposals seen yet for this issue; avoid division by zero.

            evaluations = [count / max_freq for count in self.freq_table[i]]
            approx_evaluation_functions.append(EvaluationFunction(issue, evaluations))

        # Normalised stability-based weights (sum to 1).
        total_score = sum(self.issue_weight_scores)
        approx_weights = [score / total_score for score in self.issue_weight_scores]

        return LinearUtilityFunction(approx_weights, approx_evaluation_functions)
