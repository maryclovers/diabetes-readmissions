"""does checking HbA1c in hospital go with fewer people coming back within 30 days?

follows PLAN.md. python study.py downloads the data, runs everything and writes results.json and the figures.
"""
import io
import json
import zipfile
from pathlib import Path
from urllib.request import urlopen

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = Path(__file__).parent
SOURCE = "https://archive.ics.uci.edu/static/public/296/diabetes+130-us+hospitals+for+years+1999-2008.zip"
DIED_OR_HOSPICE = [11, 13, 14, 19, 20, 21]
STILL_IN = [12]
BEFORE = ["age", "gender", "race", "admission_type", "came_from", "specialty", "main_reason", "number_diagnoses",
          "number_inpatient", "number_emergency", "number_outpatient"]


def download():
    path = HERE / "data/diabetic_data.csv"
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(zipfile.ZipFile(io.BytesIO(urlopen(SOURCE, timeout=120).read())).read("diabetic_data.csv"))
    return pd.read_csv(path, na_values="?", keep_default_na=False, low_memory=False)


def main_reason(code):
    """turns an ICD-9 code into the part of the body it is about, using the usual ICD-9 chapters."""
    if pd.isna(code) or code[0] in "EV":
        return "other"
    if code.startswith("250"):
        return "diabetes"
    number = float(code)
    for low, high, name in [(390, 459, "heart and circulation"), (460, 519, "breathing"), (520, 579, "digestion"), (580, 629, "kidneys and bladder"),
                            (710, 739, "bones and muscles"), (800, 999, "injury"), (140, 239, "cancer")]:
        if low <= int(number) <= high:
            return name
    return {785: "heart and circulation", 786: "breathing", 787: "digestion", 788: "kidneys and bladder"}.get(int(number), "other")


def choose_patients(stays):
    """returns the patients and a list saying how many were left after each step."""
    steps = [("Hospital stays in the file", len(stays))]
    stays = stays.sort_values("encounter_id").drop_duplicates("patient_nbr")
    steps.append(("First stay for each patient", len(stays)))
    stays = stays[~stays["discharge_disposition_id"].isin(DIED_OR_HOSPICE)]
    steps.append(("Left alive and not to a hospice", len(stays)))
    stays = stays[~stays["discharge_disposition_id"].isin(STILL_IN) & (stays["admission_type_id"] != 4)]
    steps.append(("Had gone home, and not a newborn", len(stays)))
    return stays, steps


def prepare(stays):
    p = stays.copy()
    p["checked"] = (p["A1Cresult"] != "None").astype(int)
    p["back"] = (p["readmitted"] == "<30").astype(int)
    p["main_reason"] = p["diag_1"].map(main_reason)
    p["race"] = p["race"].fillna("not recorded")
    p["specialty"] = p["medical_specialty"].fillna("not recorded")
    common = p["specialty"].value_counts().index[:12]
    p["specialty"] = p["specialty"].where(p["specialty"].isin(common), "something else")
    p["admission_type"] = p["admission_type_id"].map({1: "emergency", 2: "urgent", 3: "planned"}).fillna("not recorded")
    p["came_from"] = p["admission_source_id"].map({1: "referral", 2: "referral", 3: "referral", 7: "emergency room", 4: "another hospital", 5: "nursing home", 6: "another hospital"}).fillna("not recorded")
    for visits in ["number_inpatient", "number_emergency", "number_outpatient"]:
        p[visits] = p[visits].clip(upper=5)  # a few people have dozens, and they should not run the whole model
    return p


def logistic(x, y):
    """the tight tolerance matters. with the usual one it stopped before it had settled, and doing the study again in R is how I found out."""
    return LogisticRegression(max_iter=2000, C=1e4, solver="newton-cholesky", tol=1e-8).fit(x, y)


def as_numbers(p, extra=()):
    return pd.get_dummies(p[BEFORE + list(extra)], columns=[c for c in BEFORE if p[c].dtype == object or not pd.api.types.is_numeric_dtype(p[c])], drop_first=True).astype(float)


def scaled(x):
    return (x - x.mean()) / x.std().replace(0, 1)


def weights(x, checked):
    """how likely was each person to be tested? unlikely ones who were tested count for more, and the other way round."""
    chance = logistic(x, checked).predict_proba(x)[:, 1]
    w = np.where(checked == 1, checked.mean() / chance, (1 - checked.mean()) / (1 - chance))
    return np.clip(w, None, np.quantile(w, 0.995)), chance


def weighted_difference(back, checked, w):
    rate = [np.average(back[checked == group], weights=w[checked == group]) for group in (1, 0)]
    return rate[0], rate[1], rate[0] - rate[1]


def by_regression(x, checked, back):
    """a second way. fit one model, then ask it about everybody tested and everybody not tested."""
    both = np.column_stack([checked, x])
    model = logistic(both, back)
    tested, untested = both.copy(), both.copy()
    tested[:, 0], untested[:, 0] = 1, 0
    return model.predict_proba(tested)[:, 1].mean() - model.predict_proba(untested)[:, 1].mean()


def analyse(p, extra=(), samples=500, seed=1):
    x, checked, back = scaled(as_numbers(p, extra)).to_numpy(), p["checked"].to_numpy(), p["back"].to_numpy()
    w, _ = weights(x, checked)
    tested, untested, difference = weighted_difference(back, checked, w)
    rng, again = np.random.default_rng(seed), []
    for _ in range(samples):
        pick = rng.integers(0, len(p), len(p))
        w_again, _ = weights(x[pick], checked[pick])
        again.append(weighted_difference(back[pick], checked[pick], w_again))
    again = np.array(again)
    low, high = np.quantile(again[:, 2], [0.025, 0.975])
    ratio_low, ratio_high = np.quantile(again[:, 0] / again[:, 1], [0.025, 0.975])
    return {"people": len(p), "tested": int(checked.sum()), "tested_back": tested, "untested_back": untested, "difference": difference,
            "low": low, "high": high, "ratio": tested / untested, "ratio_low": ratio_low, "ratio_high": ratio_high}


def imbalance(x, checked, w):
    """the gap between the groups on each thing, measured in standard deviations."""
    def gap(weight):
        a, b = checked == 1, checked == 0
        middle = [np.average(x[g], axis=0, weights=weight[g]) for g in (a, b)]
        spread = np.sqrt((x[a].var(axis=0) + x[b].var(axis=0)) / 2)
        return np.abs(middle[0] - middle[1]) / np.where(spread == 0, 1, spread)
    return gap(np.ones(len(x))), gap(w)


def e_value(ratio):
    ratio = 1 / ratio if ratio < 1 else ratio
    return ratio + np.sqrt(ratio * (ratio - 1))


def plain_name(column):
    """main_reason_diabetes becomes main reason, diabetes"""
    start = next(b for b in BEFORE if column.startswith(b))
    rest = column[len(start) + 1:].strip("[)").replace("InternalMedicine", "internal medicine").lower()
    return {"number_inpatient": "hospital stays the year before"}.get(column, start.replace("_", " ") + (f", {rest}" if rest else ""))


def draw(result, before, after, names):
    ink, soft, yellow = "#10302a", "#7d9a8f", "#e0a800"
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "text.color": ink, "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink})
    worst = np.argsort(before)[-15:]
    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.scatter(before[worst], range(15), color=yellow, s=60, label="before weighting", zorder=3)
    ax.scatter(after[worst], range(15), color=ink, s=60, label="after weighting", zorder=3)
    ax.axvline(0.1, color=soft, linestyle="--")
    ax.set_yticks(range(15), [plain_name(names[i]) for i in worst])
    ax.set_xlabel("gap between tested and not tested, in standard deviations")
    ax.set_title("The two groups were different to begin with", loc="left", fontsize=13)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout(); fig.savefig(HERE / "figures/balance.png", dpi=160)

    rows = [("Everybody", result["main"]), ("With length of stay added", result["with_stay"]), ("Came in because of diabetes", result["diabetes"]), ("Came in for something else", result["other"])]
    fig, ax = plt.subplots(figsize=(8, 3.2))
    for y, (_, r) in enumerate(rows[::-1]):
        ax.plot([r["low"] * 100, r["high"] * 100], [y, y], color=ink, linewidth=2)
        ax.scatter(r["difference"] * 100, y, color=ink, s=60, zorder=3)
    ax.axvline(0, color=soft, linestyle="--")
    ax.set_yticks(range(4), [name for name, _ in rows[::-1]])
    ax.set_xlabel("extra people back within 30 days, per 100 tested. left of zero means fewer")
    fig.tight_layout(); fig.savefig(HERE / "figures/result.png", dpi=160)


def main():
    stays, steps = choose_patients(download())
    p = prepare(stays)
    numbers = as_numbers(p)
    x = scaled(numbers).to_numpy()
    checked = p["checked"].to_numpy()
    w, chance = weights(x, checked)
    before, after = imbalance(x, checked, w)
    crude = p.groupby("checked")["back"].mean()
    result = {
        "steps": steps, "crude_tested": crude[1], "crude_untested": crude[0], "crude_difference": crude[1] - crude[0],
        "main": analyse(p), "by_regression": by_regression(x, checked, p["back"].to_numpy()),
        "with_stay": analyse(p, extra=["time_in_hospital"]),
        "diabetes": analyse(p[p["main_reason"] == "diabetes"]), "other": analyse(p[p["main_reason"] != "diabetes"]),
        "apart_before": int((before > 0.1).sum()), "apart_after": int((after > 0.1).sum()), "worst_after": float(after.max()), "things_compared": len(before),
        "chance_range": [float(chance.min()), float(chance.max())],
    }
    result["e_value"] = e_value(result["main"]["ratio"])
    result["e_value_edge"] = 1.0 if result["main"]["low"] < 0 < result["main"]["high"] else e_value(min(result["main"]["ratio_low"], result["main"]["ratio_high"], key=lambda r: abs(np.log(r))))
    (HERE / "results.json").write_text(json.dumps(result, indent=1, default=float))
    draw(result, before, after, list(numbers.columns))
    return result


if __name__ == "__main__":
    print(json.dumps(main(), indent=1, default=lambda v: round(float(v), 5)))
