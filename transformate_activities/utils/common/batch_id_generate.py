import random

def generate_batch_id() -> str:
    """
    Generate a random Oracle Fusion-like batch ID.
    Format: starts with '300' and is 15 digits long.
    Example: 300000003651396
    """
    prefix = "2004"  # Oracle Fusion IDs usually start with 300
    remaining_length = 14 - len(prefix)
    random_digits = "".join(str(random.randint(0, 9)) for _ in range(remaining_length))
    return prefix + random_digits