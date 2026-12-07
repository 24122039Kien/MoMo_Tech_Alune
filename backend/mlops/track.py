"""
Experiment tracking and model registry (MLflow).

    python -m mlops.track

Trains every config, logs params and metrics, registers each model as "category", and gives
the alias "champion" to the one with the best cross-validation score.

The champion is chosen by cross-validation on the TRAINING data. eval.csv is only reported:
choosing by it would turn the test set into a training signal and its number would lie.
"""

from pathlib import Path

import mlflow
from mlflow import MlflowClient
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_score

from mlops.common import CONFIGS, build, eval_set, groups, training_set

HERE = Path(__file__).resolve().parent
TRACKING_URI = f"sqlite:///{(HERE / 'mlflow.db').as_posix()}"
EXPERIMENT = "category"
MODEL_NAME = "category"


def main() -> None:
    mlflow.set_tracking_uri(TRACKING_URI)
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:
        mlflow.create_experiment(EXPERIMENT, artifact_location=(HERE / "mlartifacts").as_uri())
    mlflow.set_experiment(EXPERIMENT)

    texts, labels, stats = training_set()
    test_texts, test_labels = eval_set()
    folds = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=0)
    item_of = groups(texts)
    results = []
    for name, params in CONFIGS.items():
        with mlflow.start_run(run_name=name):
            cv = cross_val_score(
                build(**params), texts, labels, cv=folds, groups=item_of, scoring="f1_macro"
            )
            model = build(**params).fit(texts, labels)
            predicted = model.predict(test_texts)
            metrics = {
                "cv_f1_macro": float(cv.mean()),
                "cv_f1_std": float(cv.std()),
                "eval_accuracy": float(accuracy_score(test_labels, predicted)),
                "eval_f1_macro": float(f1_score(test_labels, predicted, average="macro")),
            }
            mlflow.log_params({**params, "train_rows": stats["unique_texts"]})
            mlflow.log_metrics(metrics)
            info = mlflow.sklearn.log_model(
                model,
                name="model",
                registered_model_name=MODEL_NAME,
                serialization_format="cloudpickle",
            )
            results.append((metrics["cv_f1_macro"], name, info.registered_model_version, metrics))

    results.sort(reverse=True)
    _, best, version, _ = results[0]
    MlflowClient().set_registered_model_alias(MODEL_NAME, "champion", version)
    print(f"{'config':24}{'cv_f1':>8}{'eval_acc':>10}{'eval_f1':>9}")
    for _, name, _, m in results:
        print(
            f"{name:24}{m['cv_f1_macro']:8.3f}{m['eval_accuracy']:10.3f}{m['eval_f1_macro']:9.3f}"
        )
    print(f"champion -> {best} (version {version})")


if __name__ == "__main__":
    main()
