from abc import abstractmethod
import random
import time

from domains import OfferSpace, UtilityFunction
from opponent_utility_models import OpponentUtilityModel
from opponent_strategy_models import OpponentStrategyModel

class Agent:


    def __init__(self, offer_space: OfferSpace, utility_function:UtilityFunction, reservation_value:float, agent_index:int, agent_name:str):
        self.offer_space = offer_space
        self.utility_function = utility_function
        self.reservation_value = reservation_value
        self.my_index = agent_index
        self.name = agent_name
        self.opponent_index = 2 - self.my_index
        self.history = []



    def handle_turn(self, start_time:float, deadline:float, received_offer):
        
        """
        args:
            :param float start_time: The time of the start of the negotiations.
            :param float deadline: The total length of the negotiations, in seconds. For example, if deadline==10 it means the negotiations will end 10 seconds after the start of the negotiations.
            :param received_offer: The offer that was last proposed by the other agent. Will be None in the first round.
        """

        current_time = time.time() - start_time
        self.deadline = deadline

        # update the history
        if(received_offer != None):

            #convert the offer received from the opponent into a 'negotiation action' (i.e. adding the index of the agent and the current time.)
            negotiation_action = (self.opponent_index, "propose", received_offer, current_time)
            
            # add it to the history
            self.history.append(negotiation_action)


        
        (action_type, offer) = self.choose_action(current_time, received_offer)


        #convert our own proposal or acceptance into a 'negotiation action' as well.
        current_time = time.time() - start_time
        negotiation_action = (self.my_index, action_type, offer, current_time)
            
        # add it to the history
        self.history.append(negotiation_action)

        return (action_type, offer)

    @abstractmethod
    def choose_action(self, current_time:float, received_offer) -> tuple:
        pass # abstract method.
    




class RandomAgent(Agent):


    def __init__(self, offer_space: OfferSpace, utility_function:UtilityFunction, reservation_value:float, agent_index:int, agent_name="RandomAgent"):
        super().__init__(offer_space, utility_function, reservation_value, agent_index,agent_name)
       
    

    def choose_action(self, current_time:float, received_offer):

        """This method is called from the function handle_turn() in the base class Agent."""

        ## OPPONENT MODELING:
            # The RandomAgent does not use any opponent modeling.



        ## BIDDING STRATEGY:

            # Pick a random offer by selecting, from each issue, a random option.
        random_offer_as_list = []
        for issue in self.offer_space.issues:
            option = random.choice(issue.options)
            random_offer_as_list.append(option)
        
            # convert the list to a tuple.
        next_offer = tuple(random_offer_as_list)



        ## ACCEPTANCE STRATEGY
        if(len(self.history) == 0):
            # If the history is empty (i.e. we have not received any offers yet), then there is nothing to accept.
            accept_offer = False
        else:
            # Otherwise, just randomly choose whether or not to accept the last proposal with a probability of 1%.
            accept_offer = random.randint(1, 100) == 100
        



        ## RETURN SELECTED ACTION
        if(accept_offer):
            return ("accept", received_offer)      
        else:
            return ("propose", next_offer)



def get_last_received_offer(history):

    """ Extracts the last offer from the history.
        Returns 'None' if the history is empty.
    """

    if len(history) == 0:
        return None
   
    # get the last negotiation action from the history.
    last_negotiation_action = history[-1]

    # A negotiation_action is of the form (agent_index, "propose", offer, time)
    # so, to get the last received offer, we have to take the third element from this tuple, i.e. the element with index 2.
    last_received_offer = last_negotiation_action[2]

    return last_received_offer

class TimeBasedAgent(Agent):

    def __init__(self, offer_space: OfferSpace, utility_function:UtilityFunction, reservation_value:float, agent_index:int, opponent_utility_model:OpponentUtilityModel, init_value:float, target_value:float, concession_param:float, agent_name="TimeBasedAgent"):
        super().__init__(offer_space, utility_function, reservation_value, agent_index, agent_name)


        # The opponent modeling algorithm that we will use to estimate the opponent's utility funcion.
        self.opponent_model: OpponentUtilityModel = opponent_utility_model

        # The parameters that determine the aspiration function.
        self.init_value:float = init_value
        self.target_value:float = target_value
        self.concession_param:float = concession_param 

        # We use this set to store the offers that we have already proposed. This is to ensure that we don't repeat offers.
        self.proposed_by_me:set = set()


        # Determine the offer that gives us the highest utility.
        # We will propose that offer in case there is no offer that satisfies our normal criteria.
        self.most_selfish_offer = None
        highest_util = 0
        for offer in self.offer_space.get_all_offers():
            
            util = self.utility_function.get_utility(offer)

            if self.most_selfish_offer == None or util > highest_util:
                self.most_selfish_offer = offer
                highest_util = util



    def update_opponent_model(self, received_offer, current_time):
        """Update the opponent model with the received offer."""

        ## OPPONENT MODELING:
        if received_offer != None:
            self.opponent_model.update(received_offer, current_time)

    def calculate_aspiration(self, current_time):
        """Calculate the aspiration level based on current time."""

        ## 1. Calculate our aspiration level.
        exponent = 1 - (current_time / self.deadline)
        if(self.concession_param == 1):
            # In the special case that self.concession_param == 1 the standard calculation, below, would yield a division-by-zero error.
            aspiration_level = (self.init_value - self.target_value) * (exponent)  + self.target_value
        else:
            aspiration_level = (self.init_value - self.target_value) * (1-pow(self.concession_param, exponent))/(1-self.concession_param)  + self.target_value
        return aspiration_level

    def bidding_strategy(self, aspiration_level, approximate_opponent_utility):
        """Determine the next offer to propose based on aspiration level and opponent model."""

        ## BIDDING STRATEGY:

            ## 2. Determine our next offer to propose:
            #  Among all offers that haven't yet been proposed by me, and
            #  for which my utility is at least as high as my aspiration level,
            #  find the offer with highest opponent utility (according to our opponent model).

        next_offer = None
        max_opp_util = 0
        for offer in self.offer_space.get_all_offers():

            if offer in self.proposed_by_me:
                continue

            my_util = self.utility_function.get_utility(offer)
            if my_util < aspiration_level:
                continue

            if approximate_opponent_utility == None:
                break

            opp_util = approximate_opponent_utility.get_utility(offer)
            if opp_util > max_opp_util:
                max_opp_util = opp_util
                next_offer = offer


        ## If no such offer exists, propose the one that yields highest utility to us, this can be an offer already proposed.
        ## TODO Implement a better solution: propose a random offer that is higher than our aspiration level.
        if next_offer == None:
            next_offer = self.most_selfish_offer

        return next_offer

    def acceptance_strategy(self, received_offer, aspiration_level):
        """Determine whether to accept the received offer."""

        ## ACCEPTANCE STRATEGY:
        if received_offer == None:
            accept_offer = False
        else:
            #print("my asp level: " + str(aspiration_level) + " my util of received offer: " + str(self.utility_function.get_utility(received_offer)) + " my util of proposed offer: " + str(self.utility_function.get_utility(next_offer)))
            util_received_offer = self.utility_function.get_utility(received_offer)
            accept_offer = (util_received_offer >= aspiration_level and util_received_offer > self.reservation_value)
        return accept_offer

    def choose_action(self, current_time:float, received_offer):
        """This method is called from the function handle_turn() in the base class Agent."""

        # OPPONENT MODELING
        self.update_opponent_model(received_offer, current_time)
        approximate_opponent_utility = self.opponent_model.get_approximate_utility_function()

        # CALCULATE ASPIRATION
        aspiration_level = self.calculate_aspiration(current_time)

        # BIDDING STRATEGY
        next_offer = self.bidding_strategy(aspiration_level, approximate_opponent_utility)

        # ACCEPTANCE STRATEGY
        accept_offer = self.acceptance_strategy(received_offer, aspiration_level)

        # Return our decision: accept the received offer, or propose a new offer.
        if accept_offer:
            return ("accept", received_offer)
        else:
            self.proposed_by_me.add(next_offer)
            return ("propose", next_offer)


class BalancedTimeBasedAgent(TimeBasedAgent):
    """A better time-based agent with an improved bidding strategy."""

    def __init__(self, offer_space: OfferSpace, utility_function:UtilityFunction, reservation_value:float, agent_index:int, opponent_utility_model:OpponentUtilityModel, init_value:float, target_value:float, concession_param:float, agent_name="BetterTimeBasedAgent"):
        super().__init__(offer_space, utility_function, reservation_value, agent_index, opponent_utility_model, init_value, target_value, concession_param, agent_name)

    def bidding_strategy(self, aspiration_level, approximate_opponent_utility):
        """Improved bidding strategy: considers both opponent utility and own utility."""
        # Among all offers that haven't yet been proposed by me, and
        # for which my utility is at least as high as my aspiration level,
        # find the offer that maximizes a weighted combination of own and opponent utility.

        next_offer = None
        max_score = -float('inf')

        for offer in self.offer_space.get_all_offers():

            if offer in self.proposed_by_me:
                continue

            my_util = self.utility_function.get_utility(offer)
            if my_util < aspiration_level:
                continue

            if approximate_opponent_utility == None:
                # If no opponent model, use original strategy
                opp_util = 0
            else:
                opp_util = approximate_opponent_utility.get_utility(offer)

            # Weighted combination: 0.7 * own utility + 0.3 * opponent utility
            # This balances selfishness with cooperation
            score = 0.7 * my_util + 0.3 * opp_util

            if score > max_score:
                max_score = score
                next_offer = offer

        # If no such offer exists, propose the one that is closest to our aspiration level
        if next_offer is None:
            best_gap = float("inf")

            for offer in self.offer_space.get_all_offers():

                my_util = self.utility_function.get_utility(offer)

                gap = abs(my_util - aspiration_level)

                if gap < best_gap:
                    best_gap = gap
                    next_offer = offer

        return next_offer


class MiCROAgent(Agent):

    def __init__(self, offer_space: OfferSpace, utility_function:UtilityFunction, reservation_value:float, agent_index:int, agent_name="MiCROAgent"):
        super().__init__(offer_space, utility_function, reservation_value, agent_index, agent_name)

        self.num_proposed_by_me = 0

        # We use this set to store the offers that we have already received.
        self.proposed_by_opponent:set = set()

        # Create a list of offers, sorted in order of decreasing utility.
        offers = offer_space.get_all_offers()
        self.offers_sorted = sorted(offers, key=utility_function.get_utility, reverse=True)

    def update_opponent_model(self, received_offer, current_time):
        """Update opponent model - MiCRO doesn't apply any opponent modeling."""
        ## OPPONENT MODELING:
        # MiCRO doesn't apply any opponent modeling!
        pass

    def calculate_concession_status(self, received_offer):
        """Determine if we should make a concession in this round."""
        # Count how many unique proposals have so far been made by the opponent.
        self.proposed_by_opponent.add(received_offer)
        num_proposed_by_opponent = len(self.proposed_by_opponent)

        # Determine which offer we would propose next, if we are ready to concede.
        next_offer = self.offers_sorted[self.num_proposed_by_me]
        util_of_next_offer = self.utility_function.get_utility(next_offer)

        # Determine whether or not we should make a concession in this round.
        ready_to_concede = (self.num_proposed_by_me <= num_proposed_by_opponent) and (util_of_next_offer > self.reservation_value)

        return ready_to_concede, next_offer, util_of_next_offer

    def bidding_strategy(self, ready_to_concede, next_offer):
        """Determine the next offer to propose based on concession status."""

        if ready_to_concede:
            # We will be proposing a new offer (one we haven't proposed before), so we can increase this number.
            self.num_proposed_by_me += 1

            # Note: it may actually happen that we will *accept* the received offer, rather than proposing a new offer, but in that case the negotiations will be finished anyway,
            # so it no longer matters that this number is not updated correctly.

        else:
            # If we are not conceding, then randomly choose an offer that we have already proposed earlier.
            r = random.randint(0, self.num_proposed_by_me - 1)
            next_offer = self.offers_sorted[r]

        return next_offer

    def acceptance_strategy(self, received_offer, ready_to_concede, util_of_next_offer):
        """Determine whether to accept the received offer."""

        ## ACCEPTANCE STRATEGY:
        if received_offer == None:
            accept_offer = False
        else:

            # Determine our 'acceptance threshold' (i.e. the utility we are willing to accept.)
            if ready_to_concede:
                acceptance_threshold = util_of_next_offer

            else:
                lowest_proposed_offer = self.offers_sorted[self.num_proposed_by_me - 1]
                acceptance_threshold = self.utility_function.get_utility(lowest_proposed_offer)

            util_of_received_offer = self.utility_function.get_utility(received_offer)
            accept_offer = (acceptance_threshold <= util_of_received_offer)

        return accept_offer

    def choose_action(self, current_time:float, received_offer):
        """This method is called from the function handle_turn() in the base class Agent."""

        # OPPONENT MODELING
        self.update_opponent_model(received_offer, current_time)

        # CALCULATE CONCESSION STATUS
        ready_to_concede, next_offer, util_of_next_offer = self.calculate_concession_status(received_offer)

        # BIDDING STRATEGY
        next_offer = self.bidding_strategy(ready_to_concede, next_offer)

        # ACCEPTANCE STRATEGY
        accept_offer = self.acceptance_strategy(received_offer, ready_to_concede, util_of_next_offer)

        # Return our decision: accept the received offer, or propose a new offer.
        if accept_offer:
            return ("accept", received_offer)
        else:
            return ("propose", next_offer)


class MiCROAgentWithReproposing(MiCROAgent):

    def __init__(self, offer_space: OfferSpace, utility_function:UtilityFunction, reservation_value:float, agent_index:int, agent_name="MiCROAgentWithReproposing"):
        super().__init__(offer_space, utility_function, reservation_value, agent_index, agent_name)

    def apply_reproposing(self, ready_to_concede, next_offer, util_of_next_offer):
        """Apply reproposing strategy when ready to concede."""

        if ready_to_concede:

            ## In principle, we are looking for an offer that:
            #   - has not yet been proposed by us,
            #   - but that has been proposed by the opponent
            #   - and that yields utility greater than or equal to next_offer.
            #
            # Note however that, in the case of MiCRO, any offer that has strictly higher utility than next_offer has already been proposed by us.
            # Therefore, the third condition can be replaced by:
            #   - and that yields exactly the same utility as next_offer.

            # Let m be denote the number of unique offers proposed by us.
            #   Then the first m offers on the list offers_sorted have already been proposed by us.
            #   Therefore, we can start looking for reproposal candidates starting from index m.
            for i in range(self.num_proposed_by_me, len(self.offers_sorted)):

                # Calculate the utility of the next candidate offer.
                candidate_offer = self.offers_sorted[i]
                util = self.utility_function.get_utility(candidate_offer)

                if util < util_of_next_offer:

                    # The current candidate offer yields less utility than next_offer, and because the list is sorted,
                    # all following offers will also have less utility. Therefore, we can stop searching.
                    break

                if util == util_of_next_offer:
                    # as explained above, we are only interested in candiates that yield exactly the same utility as next_offer.

                    if candidate_offer in self.proposed_by_opponent:
                        # If the candidate has already been proposed by the opponent, then we have found an offer that satisfies all conditions.
                        # So, we will be proposing this one, instead of the one that was determined by MiCRO's standard bidding strategy.

                        # Make sure we switch the two offers on the sorted list.
                        # We can do this safely because they have the same utility anyway, so the list remains sorted correctly.
                        # This switch ensures that all offers proposed by us always appear on the list before any offers that haven't yet been proposed by us.
                        self.offers_sorted[i] = next_offer
                        self.offers_sorted[self.num_proposed_by_me] = candidate_offer

                        # The candidate offer will now be the one that will be proposed by our agent.
                        next_offer = candidate_offer
                else:
                    raise Exception("The list of offers seems to be sorted incorrectly.")

        return next_offer

    def choose_action(self, current_time:float, received_offer):
        """This method is called from the function handle_turn() in the base class Agent."""

        # OPPONENT MODELING
        self.update_opponent_model(received_offer, current_time)

        # CALCULATE CONCESSION STATUS
        ready_to_concede, next_offer, util_of_next_offer = self.calculate_concession_status(received_offer)

        # BIDDING STRATEGY
        next_offer = self.bidding_strategy(ready_to_concede, next_offer)

        # APPLY REPROPOSING
        next_offer = self.apply_reproposing(ready_to_concede, next_offer, util_of_next_offer)

        # ACCEPTANCE STRATEGY
        accept_offer = self.acceptance_strategy(received_offer, ready_to_concede, util_of_next_offer)

        # Return our decision: accept the received offer, or propose a new offer.
        if accept_offer:
            return ("accept", received_offer)
        else:
            return ("propose", next_offer)



class AdaptiveAgent(Agent):

    def __init__(self, offer_space: OfferSpace, utility_function:UtilityFunction, reservation_value:float, agent_index:int, opponent_utility_model:OpponentUtilityModel, opponent_strategy_model:OpponentStrategyModel, init_value:float, minimum_target_value:float, concession_param:float, agent_name="AdaptiveAgent"):
        super().__init__(offer_space, utility_function, reservation_value, agent_index, agent_name)


        # The opponent modeling algorithm that we will use to estimate the opponent's utility funcion.
        self.opponent_utility_model:OpponentUtilityModel = opponent_utility_model

        # The opponent modeling algorithm that we will use to estimate the opponent's future proposals.
        self.opponent_strategy_model:OpponentStrategyModel = opponent_strategy_model

        # The parameters that determine the aspiration function.
        self.init_value:float = init_value
        self.minimum_target_value:float = minimum_target_value
        self.concession_param:float = concession_param

        # We use this set to store the offers that we have already proposed. This is to ensure that we don't repeat offers.
        self.proposed_by_me:set = set()


        # Determine the offer that gives us the highest utility.
        # We will propose that offer in case there is no offer that satisfies our normal criteria.
        self.max_offer = None
        highest_util = 0
        for offer in self.offer_space.get_all_offers():
            
            util = self.utility_function.get_utility(offer)

            if self.max_offer == None or util > highest_util:
                self.max_offer = offer
                highest_util = util



    def update_opponent_model(self, received_offer, current_time):
        """Update the opponent models with the received offer."""

        ## OPPONENT MODELING:
        if received_offer != None:
            self.opponent_utility_model.update(received_offer, current_time)
            self.opponent_strategy_model.update(received_offer, current_time)

    def calculate_target_value(self, current_time):
        """Calculate the target value using the opponent strategy model."""

        # use the opponent strategy model to determine our target value.
        target_time = max(self.deadline*0.95, current_time)

        if current_time == 0:
            target_value = self.utility_function.get_utility(self.max_offer)
        else:

            target_value = self.opponent_strategy_model.predict(current_time, target_time)
            #print("target_value: " + str(target_value))

            # Make sure that the target value does not get lower than the minimum target value.
            target_value =  max(target_value, self.minimum_target_value)

        return target_value, target_time

    def calculate_aspiration(self, current_time, target_value, target_time):
        """Calculate the aspiration level based on current time and target value."""

        ## 1. Calculate our aspiration level.
        exponent = 1 - (current_time / target_time)
        if(self.concession_param == 1):
            # In the special case that self.concession_param == 1 the standard calculation, below, would yield a division-by-zero error.
            aspiration_level = (self.init_value - target_value) * (exponent)  + target_value
        else:
            aspiration_level = (self.init_value - target_value) * (1-pow(self.concession_param, exponent))/(1-self.concession_param)  + target_value
        return aspiration_level

    def bidding_strategy(self, aspiration_level, approximate_opponent_utility):
        """Determine the next offer to propose based on aspiration level and opponent model."""

        ## BIDDING STRATEGY:

            ## 2. Determine our next offer to propose:
            #  Among all offers that haven't yet been proposed by me, and
            #  for which my utility is at least as high as my aspiration level,
            #  find the offer with highest opponent utility (according to our opponent model).

        next_offer = None
        max_opp_util = 0
        for offer in self.offer_space.get_all_offers():

            if offer in self.proposed_by_me:
                continue

            my_util = self.utility_function.get_utility(offer)
            if my_util < aspiration_level:
                continue

            if approximate_opponent_utility == None:
                break

            opp_util = approximate_opponent_utility.get_utility(offer)
            if opp_util > max_opp_util:
                max_opp_util = opp_util
                next_offer = offer


        ## If no such offer exists, propose the one that yields highest utility to us.
        ## TODO Implement a better solution: propose a random offer that is higher than our aspiration level.
        if next_offer == None:
            next_offer = self.max_offer

        return next_offer

    def acceptance_strategy(self, received_offer, aspiration_level):
        """Determine whether to accept the received offer."""

        ## ACCEPTANCE STRATEGY:
        if received_offer == None:
            accept_offer = False
        else:
            #print("my asp level: " + str(aspiration_level) + " my util of received offer: " + str(self.utility_function.get_utility(received_offer)) + " my util of proposed offer: " + str(self.utility_function.get_utility(next_offer)))
            util_received_offer = self.utility_function.get_utility(received_offer)
            accept_offer = (util_received_offer >= aspiration_level and util_received_offer > self.reservation_value)
        return accept_offer

    def choose_action(self, current_time:float, received_offer):
        """This method is called from the function handle_turn() in the base class Agent."""

        # OPPONENT MODELING
        self.update_opponent_model(received_offer, current_time)
        approximate_opponent_utility = self.opponent_utility_model.get_approximate_utility_function()

        # CALCULATE TARGET VALUE
        target_value, target_time = self.calculate_target_value(current_time)

        # CALCULATE ASPIRATION
        aspiration_level = self.calculate_aspiration(current_time, target_value, target_time)

        # BIDDING STRATEGY
        next_offer = self.bidding_strategy(aspiration_level, approximate_opponent_utility)

        # ACCEPTANCE STRATEGY
        accept_offer = self.acceptance_strategy(received_offer, aspiration_level)

        # Return our decision: accept the received offer, or propose a new offer.
        if accept_offer:
            return ("accept", received_offer)
        else:
            self.proposed_by_me.add(next_offer)
            return ("propose", next_offer)


class BalancedAdaptiveAgent(AdaptiveAgent):
    """A balanced adaptive agent with an improved bidding strategy."""

    def __init__(self, offer_space: OfferSpace, utility_function:UtilityFunction, reservation_value:float, agent_index:int, opponent_utility_model:OpponentUtilityModel, opponent_strategy_model:OpponentStrategyModel, init_value:float, minimum_target_value:float, concession_param:float, agent_name="BalancedAdaptiveAgent"):
        super().__init__(offer_space, utility_function, reservation_value, agent_index, opponent_utility_model, opponent_strategy_model, init_value, minimum_target_value, concession_param, agent_name)

    def bidding_strategy(self, aspiration_level, approximate_opponent_utility):
        """Improved bidding strategy: considers both opponent utility and own utility."""

        ## BIDDING STRATEGY:

            ## 2. Determine our next offer to propose:
            #  Among all offers that haven't yet been proposed by me, and
            #  for which my utility is at least as high as my aspiration level,
            #  find the offer that maximizes a weighted combination of own and opponent utility.

        next_offer = None
        max_score = -float('inf')

        for offer in self.offer_space.get_all_offers():

            if offer in self.proposed_by_me:
                continue

            my_util = self.utility_function.get_utility(offer)
            if my_util < aspiration_level:
                continue

            if approximate_opponent_utility == None:
                # If no opponent model, use original strategy
                opp_util = 0
            else:
                opp_util = approximate_opponent_utility.get_utility(offer)

            # Weighted combination: 0.7 * own utility + 0.3 * opponent utility
            # This balances selfishness with cooperation
            score = 0.7 * my_util + 0.3 * opp_util

            if score > max_score:
                max_score = score
                next_offer = offer

        ## If no such offer exists, propose the one that is closest to our aspiration level
        if next_offer is None:
            best_gap = float("inf")

            for offer in self.offer_space.get_all_offers():

                my_util = self.utility_function.get_utility(offer)

                gap = abs(my_util - aspiration_level)

                if gap < best_gap:
                    best_gap = gap
                    next_offer = offer

        return next_offer

