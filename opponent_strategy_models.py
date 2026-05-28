


from abc import abstractmethod


from domains import OfferSpace, UtilityFunction



class OpponentStrategyModel:

    """ Abstract base class for any algorithm to estimate the opponent's strategy. """
    
    @abstractmethod
    def update(self, received_offer, time:float) -> None:
        pass 

    @abstractmethod
    def predict(self, current_time:float, prediction_time:float) -> float:
        
        """ 
        Returns a prediction of the highest utility that the opponent will have proposed to us at the 'prediction time' 
        
        args:
            :param current_time float: The time at which the prediction is made.
            :param prediction_time float: The time for which we are making the prediction
        
        """
        pass




class SimpleOpponentStrategyModel(OpponentStrategyModel):

    """ A very simple algorithm to estimate how far the opponent will be willing to concede. 
        It simply takes the highest utility that the opponent has so far proposed to us, and then makes a linear extrapolation to the deadline.
    """

    def __init__(self, offer_space:OfferSpace, my_utility_function: UtilityFunction):
    
        self.my_utility_function = my_utility_function

        # Determine the highest utility and the lowest utility we can possibly achieve in this domain.
        self.max_utility = -float('inf')
        self.min_utility = float('inf')
        for offer in offer_space.get_all_offers():
            util = my_utility_function.get_utility(offer)
            self.max_utility = max(self.max_utility, util)
            self.min_utility = min(self.min_utility, util)

        # The highest utility we have so far received.
        self.highest_utility_received = -float('inf')


    def update(self, received_offer, time:float) -> None:

        # Calculate the utility of the received offer.
        util_of_received_offer = self.my_utility_function.get_utility(received_offer)

        # Update the highest utility among any received offers.
        self.highest_utility_received = max(self.highest_utility_received, util_of_received_offer)


    def predict(self, current_time:float, prediction_time:float) -> float:
        
        """ 
        Returns a prediction of the highest utility that the opponent will have proposed to us at the 'prediction time' 
        
        args:
            :param current_time float: The time at which the prediction is made.
            :param prediction_time float: The time for which we are making the prediction
        
        """

        #print("predict: current_time: " + str(current_time) + " prediction time: " + str(prediction_time) )
        #print("self.highest_utility_received: " + str(self.highest_utility_received))

        # Extrapolate the hightest utility received so far, to the the prediction time.
        predicted_utility = self.min_utility + (prediction_time / current_time) * (self.highest_utility_received - self.min_utility)

        # Make sure that the predicted utility is not higher than the maximum utility.
        predicted_utility = min(predicted_utility, self.max_utility)

        #print("predicted_utility: " + str(predicted_utility))

        return predicted_utility


class TunedSimpleOpponentStrategyModel(SimpleOpponentStrategyModel):
    """
    A small refinement of SimpleOpponentStrategyModel. It keeps exactly the same
    linear-extrapolation approach (extrapolate the best-received utility to the
    prediction time) but adds two small changes:

      1. A robustness guard so predict() never divides by zero.
      2. A tunable 'concession_exponent' (beta) applied to the time ratio, which
         shapes how quickly the target concedes toward the best-seen offer as the
         deadline approaches.

    concession_exponent == 1.0  -> identical to SimpleOpponentStrategyModel.
    concession_exponent  > 1.0  -> stays demanding for longer (slower end-game concession).
    concession_exponent  < 1.0  -> concedes toward the best-seen offer sooner.
    """

    def __init__(self, offer_space: OfferSpace, my_utility_function: UtilityFunction, concession_exponent: float = 1.0):
        super().__init__(offer_space, my_utility_function)
        self.concession_exponent = concession_exponent

    def predict(self, current_time: float, prediction_time: float) -> float:
        # Guard against division by zero / explosion at the very first prediction.
        effective_current = max(current_time, 1e-9)

        ratio = prediction_time / effective_current
        predicted = self.min_utility + (ratio ** self.concession_exponent) * (
            self.highest_utility_received - self.min_utility
        )

        # Never predict above the best offer that actually exists in this domain.
        return min(predicted, self.max_utility)


class RegressionOpponentStrategyModel(OpponentStrategyModel):
    """
    Predict's the opponent's eventual concession by fitting a linear regression
    to the running-max utility they have offered us over time, rather than
    extrapolating from a fixed anchor at t=0.
    """

    def __init__(self, offer_space:OfferSpace, my_utility_function: UtilityFunction):
        self.my_utility_function = my_utility_function
        self.max_utility = max(my_utility_function.get_utility(o) for o in offer_space.get_all_offers())
        self.min_utility = min(my_utility_function.get_utility(o) for o in offer_space.get_all_offers())
        self.highest_utility_received = -float('inf')
        self.times = []
        self.utilities = []

    def update(self, received_offer, time:float) -> None:
        # get current utility
        util = self.my_utility_function.get_utility(received_offer)
        # get max utility considering current one
        self.highest_utility_received = max(self.highest_utility_received, util)
        # update time
        self.times.append(time)
        # update utilities
        self.utilities.append(self.highest_utility_received)

    def predict(self, current_time:float, prediction_time:float) -> float:
        n = len(self.times)
        if n < 2:
            # if not enough points, return the best offer seen so far
            return min(max(self.highest_utility_received, self.min_utility), self.max_utility)

        mean_t = sum(self.times) / n
        mean_u = sum(self.utilities) / n
        Sxx= sum((t - mean_t) ** 2 for t in self.times)

        if Sxx < 1e-12:
            # avoid division by zero
            predicted = self.highest_utility_received
        else:
            Sxy = sum((self.times[i] - mean_t) * (self.utilities[i] - mean_u) for i in range(n))
            slope = Sxy / Sxx
            predicted = (mean_u - slope * mean_t) + slope * prediction_time
        
        # The opponent won't retract below what they already offered,
        # and can't exceed the best possible offer for us
        return min(max(predicted, self.highest_utility_received), self.max_utility)
