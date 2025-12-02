import json
import os
from pathlib import Path

import joblib
import mlflow
import pandas as pd
import yaml
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, r2_score
from sklearn.model_selection import train_test_split


def load_params(params_path: Path) -> dict:
    """params.yaml dosyasını okuyup Python sözlüğü olarak döndürür."""
    with params_path.open("r", encoding="utf-8") as f:
        params = yaml.safe_load(f)
    return params or {}


def main() -> None:
    # Dosya yolları
    params_path = Path("params.yaml")
    data_path = Path("data/raw/kaggle_raw.csv")  # download stage sonrası oluşturulan dosya
    model_path = Path("models/model.pkl")
    metrics_path = Path("metrics.json")

    if not params_path.exists():
        raise FileNotFoundError("Hata: 'params.yaml' dosyası bulunamadı.")

    # Parametreleri yükle
    params = load_params(params_path)
    train_params = params.get("train", {})

    test_size = float(train_params.get("test_size", 0.25))
    random_state = int(train_params.get("random_state", 17))
    n_estimators = int(train_params.get("n_estimators", 120))
    max_depth = train_params.get("max_depth", 7)
    max_depth = int(max_depth) if max_depth is not None else None
    target_column = train_params.get("target_column", "quality")

    print("Hiperparametreler yüklendi:", train_params)

    # Veri setini yükle
    if not data_path.exists():
        raise FileNotFoundError(
            "Veri dosyası bulunamadı: 'data/raw/kaggle_raw.csv'. "
            "Önce DVC download stage çalışmalıdır."
        )

    df = pd.read_csv(data_path)
    num_rows, num_cols = df.shape
    print(f"{num_rows} satır ve {num_cols} kolon içeren veri seti yüklendi.")

    if target_column not in df.columns:
        raise ValueError(
            f"Hedef kolon '{target_column}' veri setinde bulunamadı. "
            "Lütfen params.yaml içindeki 'train.target_column' değerini kontrol edin."
        )

    print(f"Kullanılan hedef kolon: '{target_column}'")

    # X ve y
    X = df.drop(columns=[target_column])
    y = df[target_column]

    # Eğitim/test ayırma
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state
    )

    # RandomForest Regressor eğitimi
    model = RandomForestRegressor(
        n_estimators=n_estimators,
        max_depth=max_depth,
        random_state=random_state
    )

    print("Model eğitimi başladı...")
    model.fit(X_train, y_train)
    print("Model eğitimi tamamlandı.")

    from math import sqrt

    # Test tahminleri
    y_pred = model.predict(X_test)

    # RMSE ve R2 hesapla
    rmse = sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)

    metrics = {
        "rmse": rmse,
        "r2_score": r2
    }

    print(f"Test RMSE: {rmse:.4f}")
    print(f"Test R2 Score: {r2:.4f}")

    # Metrikleri JSON dosyasına kaydet
    with metrics_path.open("w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=4)

    print("Metrikler 'metrics.json' dosyasına yazıldı.")

    # Modeli kaydet
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_path)
    print("Model 'models/model.pkl' olarak kaydedildi.")

    # MLflow ayarları
    tracking_uri = os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000")
    mlflow.set_tracking_uri("file:./mlruns")

    experiment_name = "wine-quality-regression"
    mlflow.set_experiment(experiment_name)

    print(f"MLflow tracking URI: {tracking_uri}")
    print(f"MLflow deney adı: {experiment_name}")

    # MLflow log
    with mlflow.start_run():
        mlflow.log_params(train_params)

        mlflow.log_metric("rmse", rmse)
        mlflow.log_metric("r2_score", r2)

        mlflow.log_artifact(str(model_path), artifact_path="model")

        print("MLflow run başarıyla tamamlandı.")


if __name__ == "__main__":
    main()
