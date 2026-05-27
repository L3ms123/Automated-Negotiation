from domain_generator import generate_domain
from tournament_v2 import domain_entry

SIZE_PRESETS = {
    "small":  (2, 3, 3, 4),
    "medium": (3, 5, 3, 5),
    "large":  (5, 7, 4, 6),
}

COMPET_PRESETS = {
    "high": 1.4,
    "med":  1.7,
    "low":  1.95,
}

STRICT_PRESETS = {                
    "strict": True,
    "loose":  False,
}

def build_domain_set(per_cell: int = 3, seed: int | None = 42):
    import random
    if seed is not None:
        random.seed(seed)

    entries = []
    next_id = 0
    for size_name, (min_i, max_i, min_o, max_o) in SIZE_PRESETS.items():
        for comp_name, max_util in COMPET_PRESETS.items():
            for strict_name, strict_value in STRICT_PRESETS.items():   # NEW
                for k in range(per_cell):
                    name = f"{size_name}_{comp_name}_{strict_name}_{k}"
                    domain = generate_domain(
                        domain_name=name,
                        min_num_issues=min_i, max_num_issues=max_i,
                        min_issue_size=min_o, max_issue_size=max_o,
                        max_util_sum=max_util,
                        strict=strict_value,                            # NEW
                    )
                    entries.append(domain_entry(next_id, domain, strict=strict_value))
                    next_id += 1
    return entries
