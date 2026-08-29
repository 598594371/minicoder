def mean(values):
    items = list(values)
    if not items:
        return 0.0
    return sum(items) / len(items)
