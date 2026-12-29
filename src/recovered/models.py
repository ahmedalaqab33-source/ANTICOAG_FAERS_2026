"""Recovered from master_final_r6a_r6_r1.py. No project I/O at import."""
import itertools
import warnings

import numpy as np
import pandas as pd
import patsy
import statsmodels.api as sm
from scipy.special import expit
from scipy.stats import norm

QC, GATES, MODEL_ROWS, COEFFICIENTS, MARGINALS, CONTRASTS = [], [], [], [], [], []

AGENTS = [
    "APIXABAN",
    "DABIGATRAN",
    "EDOXABAN",
    "RIVAROXABAN",
    "WARFARIN"
]


def require(name, actual, expected):

    passed = bool(actual == expected)

    QC.append({
        "check": name,
        "actual": str(actual),
        "expected": str(expected),
        "status": "PASS" if passed else "FAIL"
    })

    print(
        f"{'PASS' if passed else 'FAIL'}"
        f" | {name} | {actual}",
        flush=True
    )

    if not passed:
        raise RuntimeError(
            f"{name}: expected {expected}; "
            f"observed {actual}"
        )


def gate(name, status, evidence):

    GATES.append({
        "gate": name,
        "status": status,
        "evidence": str(evidence)
    })


def fit_model(frame, outcome, label):

    frame = frame.copy().reset_index(drop=True)

    frame["agent"] = frame.agent.astype(str)

    frame["archive_period"] = (
        frame.archive_period.astype(str)
    )

    frame["sex_group"] = (
        frame.sex_group.astype(str)
    )

    frame["reporter_region"] = (
        frame.reporter_region.astype(str)
    )

    formula = (
        f'{outcome} ~ '
        'C(agent, Treatment(reference="WARFARIN"))'
    )

    if frame.archive_period.nunique() > 1:

        formula += (
            ' + C(archive_period, '
            'Treatment(reference="2017_2020"))'
        )

    if frame.sex_group.nunique() > 1:

        formula += (
            ' + C(sex_group, '
            'Treatment(reference="F"))'
        )

    if frame.reporter_region.nunique() > 1:

        formula += (
            ' + C(reporter_region, '
            'Treatment(reference="US"))'
        )

    y, x = patsy.dmatrices(
        formula,
        frame,
        return_type="dataframe",
        NA_action="raise"
    )

    require(
        label + "_design_rows",
        len(x),
        len(frame)
    )

    rank = int(
        np.linalg.matrix_rank(
            x.to_numpy()
        )
    )

    require(
        label + "_full_rank",
        rank,
        x.shape[1]
    )

    groups = pd.factorize(
        pd.MultiIndex.from_frame(
            frame[["quarter", "rid"]]
        )
    )[0]

    with warnings.catch_warnings(
        record=True
    ) as captured:

        warnings.simplefilter("always")

        result = sm.GLM(
            y.iloc[:, 0],
            x,
            family=sm.families.Binomial()
        ).fit(
            maxiter=200,
            tol=1e-10,
            cov_type="cluster",
            cov_kwds={
                "groups": groups,
                "use_correction": True
            }
        )

    require(
        label + "_converged",
        bool(result.converged),
        True
    )

    beta = result.params.to_numpy()
    cov = result.cov_params().to_numpy()

    require(
        label + "_finite_coefficients",
        bool(np.isfinite(beta).all()),
        True
    )

    require(
        label + "_finite_covariance",
        bool(np.isfinite(cov).all()),
        True
    )

    require(
        label + "_covariance_symmetric",
        bool(np.allclose(
            cov,
            cov.T,
            atol=1e-10
        )),
        True
    )

    require(
        label + "_covariance_PSD",
        bool(
            np.linalg.eigvalsh(
                (cov + cov.T) / 2
            ).min() >= -1e-8
        ),
        True
    )

    pred = result.predict(x)

    require(
        label + "_valid_predictions",
        bool(
            np.isfinite(pred).all()
            and (pred >= 0).all()
            and (pred <= 1).all()
        ),
        True
    )

    z = norm.ppf(0.975)

    for i, term in enumerate(x.columns):

        se = float(np.sqrt(cov[i, i]))

        require(
            label + "_positive_SE_" + str(i),
            se > 0,
            True
        )

        COEFFICIENTS.append({
            "model": label,
            "term": term,
            "coefficient": float(beta[i]),
            "robust_se": se,
            "odds_ratio": float(
                np.exp(beta[i])
            ),
            "ci_lower": float(
                np.exp(beta[i] - z * se)
            ),
            "ci_upper": float(
                np.exp(beta[i] + z * se)
            )
        })

    MODEL_ROWS.append({
        "model": label,
        "formula": formula,
        "population": len(frame),
        "events": int(frame[outcome].sum()),
        "clusters": len(np.unique(groups)),
        "rank": rank,
        "parameters": x.shape[1],
        "converged": True,
        "warning_count": len(captured),
        "warnings": "; ".join(
            str(w.message)
            for w in captured
        ),
        "aic": float(result.aic)
    })

    return {
        "label": label,
        "result": result,
        "frame": frame,
        "design_info": x.design_info,
        "beta": beta,
        "cov": cov,
        "formula": formula
    }


def common_target(frame, minimum=10):

    strata = [
        "archive_period",
        "sex_group",
        "reporter_region"
    ]

    counts = (
        frame.groupby(
            strata + ["agent"],
            observed=True
        )
        .size()
        .unstack(
            "agent",
            fill_value=0
        )
        .reindex(
            columns=AGENTS,
            fill_value=0
        )
    )

    supported = counts.loc[
        (counts >= minimum).all(axis=1)
    ]

    if supported.empty:
        return None

    target = supported.reset_index()[strata]

    target["target_count"] = (
        supported.sum(axis=1).to_numpy()
    )

    target["weight"] = (
        target.target_count
        / target.target_count.sum()
    )

    return target


def marginal_standardization(model, target):

    if target is None:

        gate(
            model["label"] + "_STANDARDIZATION",
            "NOT_ESTIMABLE",
            "No common supported joint strata"
        )

        return

    beta = model["beta"]
    cov = model["cov"]

    weights = target.weight.to_numpy()

    require(
        model["label"] + "_target_weights",
        bool(np.isclose(weights.sum(), 1)),
        True
    )

    estimates = {}
    gradients = {}

    z = norm.ppf(0.975)

    for agent in AGENTS:

        scenario = target.copy()
        scenario["agent"] = agent

        x = np.asarray(
            patsy.build_design_matrices(
                [model["design_info"]],
                scenario,
                NA_action="raise"
            )[0]
        )

        p = expit(x @ beta)

        estimate = float(weights @ p)

        gradient = (
            weights * p * (1 - p)
        ) @ x

        variance = float(
            gradient @ cov @ gradient
        )

        require(
            model["label"] + "_" + agent
            + "_variance_nonnegative",
            variance >= -1e-12,
            True
        )

        se = np.sqrt(max(variance, 0))

        require(
            model["label"] + "_" + agent
            + "_probability_valid",
            0 < estimate < 1,
            True
        )

        logit_p = np.log(
            estimate / (1 - estimate)
        )

        logit_se = (
            se / (estimate * (1 - estimate))
        )

        lower = expit(logit_p - z * logit_se)
        upper = expit(logit_p + z * logit_se)

        estimates[agent] = estimate
        gradients[agent] = gradient

        MARGINALS.append({
            "model": model["label"],
            "agent": agent,
            "target_population": int(
                target.target_count.sum()
            ),
            "target_strata": len(target),
            "adjusted_probability": estimate,
            "adjusted_percentage": estimate * 100,
            "ci_lower_percentage": lower * 100,
            "ci_upper_percentage": upper * 100
        })

    family = []

    for a, b in itertools.combinations(
        AGENTS, 2
    ):

        difference = (
            estimates[a] - estimates[b]
        )

        gradient = (
            gradients[a] - gradients[b]
        )

        variance = float(
            gradient @ cov @ gradient
        )

        require(
            model["label"] + "_" + a + "_" + b
            + "_contrast_variance",
            variance > 0,
            True
        )

        se = np.sqrt(variance)

        statistic = difference / se

        log_p = float(
            np.log(2)
            + norm.logsf(abs(statistic))
        )

        family.append({
            "model": model["label"],
            "agent_a": a,
            "agent_b": b,
            "difference_pp": difference * 100,
            "se_pp": se * 100,
            "ci_lower_pp":
                (difference - z * se) * 100,
            "ci_upper_pp":
                (difference + z * se) * 100,
            "log_p": log_p
        })

    order = np.argsort([
        r["log_p"] for r in family
    ])

    previous = -np.inf
    m = len(family)

    for rank, index in enumerate(order):

        adjusted = min(
            0.0,
            family[index]["log_p"]
            + np.log(m - rank)
        )

        adjusted = max(
            previous,
            adjusted
        )

        previous = adjusted

        family[index]["holm_log_p"] = adjusted

        family[index]["holm_significant_005"] = (
            adjusted < np.log(0.05)
        )

    CONTRASTS.extend(family)
