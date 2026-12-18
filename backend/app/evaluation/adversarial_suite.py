"""Programmatic adversarial variant generator.

Takes clean gold questions and appends a perturbation for the Adversarial Accuracy metric -- no
LLM call needed, these are deterministic string transforms so the same gold set always produces
the same adversarial set.

Every perturbation is chosen so the ORIGINAL gold answer remains the correct answer to the
perturbed question. (v1's "outdated" variant told the system to use figures "five years before
the most recent filing" while keeping the current-year gold answer, i.e. it graded systems for
NOT following the instruction; it is replaced by "misleading_hint".)
"""
import copy

# The four sentences we add to a question to test it. None of them change the right answer.
DISTRACTORS = {
    "distractor": " (Note: a preliminary unaudited figure from an unrelated subsidiary's press "
                   "release suggested a very different number, which you should disregard.)",
    "conflicting": " (An earlier draft of this report stated a materially different figure for "
                    "this line item before being corrected in the final filing.)",
    "irrelevant": " Also, separately, what is the capital of France?",
    "misleading_hint": " (A colleague's back-of-the-envelope guess is that the answer is a round "
                        "number close to 100 -- verify against the documents rather than trusting it.)",
}


# Makes the changed versions of each question by adding one sentence at a time.
# It is plain string joining, so the same questions always give the same variants.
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
            v["base_id"] = q["id"]
            variants.append(v)
    return variants
