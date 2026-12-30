import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from study import as_numbers, by_regression, choose_patients, e_value, imbalance, main_reason, prepare, scaled, weighted_difference, weights


@pytest.mark.parametrize("code, reason", [("250.83", "diabetes"), ("428", "heart and circulation"), ("786", "breathing"), ("V57", "other"), ("E909", "other"), (np.nan, "other"), ("8", "other"), ("459.9", "heart and circulation")])
def test_codes(code, reason):
    assert main_reason(code) == reason


def stays(**changes):
    row = {"encounter_id": 1, "patient_nbr": 1, "discharge_disposition_id": 1, "admission_type_id": 1, "admission_source_id": 7, "A1Cresult": "None", "readmitted": "NO",
           "diag_1": "428", "race": "Caucasian", "medical_specialty": np.nan, "age": "[60-70)", "gender": "Female", "number_diagnoses": 5, "number_inpatient": 0, "number_emergency": 0, "number_outpatient": 0}
    return row | changes


def test_only_the_first_stay_counts_even_when_the_file_is_out_of_order():
    kept, _ = choose_patients(pd.DataFrame([stays(encounter_id=9), stays(encounter_id=2), stays(encounter_id=5)]))
    assert kept["encounter_id"].tolist() == [2]


def test_someone_who_died_on_a_later_visit_still_counts_for_the_first():
    kept, _ = choose_patients(pd.DataFrame([stays(encounter_id=1), stays(encounter_id=2, discharge_disposition_id=11)]))
    assert len(kept) == 1


def test_died_hospice_and_newborn_are_left_out():
    kept, _ = choose_patients(pd.DataFrame([stays(patient_nbr=n, discharge_disposition_id=d) for n, d in enumerate([1, 11, 13, 14, 19, 20, 21, 12])] + [stays(patient_nbr=99, admission_type_id=4)]))
    assert kept["patient_nbr"].tolist() == [0]


def test_back_later_than_30_days_is_a_no():
    p = prepare(pd.DataFrame([stays(readmitted=r) for r in ["<30", ">30", "NO"]]))
    assert p["back"].tolist() == [1, 0, 0]


def made_up(effect, n=40_000):
    """sicker people get tested more and come back more. the test itself changes the risk by `effect`."""
    rng = np.random.default_rng(3)
    sick = rng.normal(size=n)
    checked = (rng.random(n) < 1 / (1 + np.exp(1 - sick))).astype(int)
    back = (rng.random(n) < np.clip(0.2 + 0.08 * sick + effect * checked, 0, 1)).astype(int)
    return sick.reshape(-1, 1), checked, back


@pytest.mark.parametrize("effect", [0, -0.05])
def test_it_finds_the_right_answer_when_i_know_what_it_is(effect):
    x, checked, back = made_up(effect)
    unfair = back[checked == 1].mean() - back[checked == 0].mean()
    fair = weighted_difference(back, checked, weights(x, checked)[0])[2]
    assert abs(fair - effect) < 0.015 < abs(unfair - effect)
    assert abs(by_regression(x, checked, back) - effect) < 0.015


def test_weighting_makes_the_groups_alike():
    x, checked, _ = made_up(0)
    before, after = imbalance(x, checked, weights(x, checked)[0])
    assert before[0] > 0.5 and after[0] < before[0] / 5


def test_e_value():
    assert e_value(1) == 1 and round(e_value(2), 2) == 3.41 and round(e_value(0.5), 2) == 3.41  # the published example
