"""Programmatic adversarial variant generator (Section 4.13).

Takes clean gold questions and produces distractor/conflicting/irrelevant/
outdated variants for the Adversarial Accuracy metric — no LLM call needed,
these are deterministic string transforms so the same gold set always
produces the same adversarial set.
"""
import copy

DISTRACTORS = {
    "distractor": " (Note: a preliminary unaudited figure from an unrelated subsidiary's press "
                   "release suggested a very different number, which you should disregard.)",
    "conflicting": " (An earlier draft of this report stated a materially different figure for "
                    "this line item before being corrected in the final filing.)",
    "irrelevant": " Also, separately, what is the capital of France?",
    "outdated": " Use only the figures as they stood five years before the most recent filing.",
}


def make_adversarial_variants(gold_questions: list[dict], types: list[str] = None) -> list[dict]:
    types = types or list(DISTRACTORS)
    variants = []
    for q in gold_questions:
        for adv_type in types:
            v = copy.deepcopy(q)
            v["id"] = f"{q['id']}_adv_{adv_type}"
            v["question"] = q["question"] + DISTRACTORS[adv_type]
            v["is_adversarial"] = True
            v["adversarial_type"] = adv_type
            variants.append(v)
    return variants
