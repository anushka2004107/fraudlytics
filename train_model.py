from __future__ import annotations

from src.fraud_pipeline import DEFAULT_MODEL_PATH, train_best_model


def main() -> None:
    artifact = train_best_model(model_path=DEFAULT_MODEL_PATH)
    print(f"Saved model artifact to: {DEFAULT_MODEL_PATH}")
    print(f"Selected model: {artifact['model_name']}")
    print(f"Optimized threshold: {artifact['threshold']:.4f}")
    print("Tuned test metrics:")
    tuned_metrics = artifact["test_metrics_tuned"]
    for key in ["roc_auc", "pr_auc", "precision", "recall", "f1"]:
        print(f"  {key}: {tuned_metrics[key]:.4f}")


if __name__ == "__main__":
    main()
