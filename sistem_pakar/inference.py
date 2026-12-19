"""Positive-evidence CF combination; scores are not medical probabilities."""
def calculate_scores(selected, rules):
    scores = {}
    for g, weight in selected:
        for rule in rules:
            if rule['gid'] == g['id']:
                contribution = weight * rule['cf_pakar']
                if contribution > 0:
                    old = scores.get(rule['id'], 0)
                    scores[rule['id']] = old + contribution * (1-old)
    return scores
