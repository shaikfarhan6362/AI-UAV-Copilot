"""
Machine Learning Anomaly Detection using Isolation Forest.
Trained on nominal UAV flight dynamics to score multivariate telemetry deviations.
"""

import numpy as np
from sklearn.ensemble import IsolationForest
from typing import Dict, Any, Tuple, Optional
import os


class IsolationForestAnomalyDetector:
    def __init__(self, contamination: float = 0.03, random_state: int = 42):
        self.contamination = contamination
        self.random_state = random_state
        self.model: Optional[IsolationForest] = None
        self.is_trained: bool = False
        self._train_nominal_baseline()

    def _train_nominal_baseline(self) -> None:
        """
        Trains Isolation Forest on synthetic nominal flight telemetry envelope.
        Features:
        0: battery_voltage (14.2 to 16.8 V)
        1: battery_percentage (25 to 100 %)
        2: altitude (15 to 65 m)
        3: horizontal_speed (0 to 12.0 m/s)
        4: vertical_speed (-2.0 to 2.5 m/s)
        5: total_acceleration (0 to 2.5 m/s^2)
        6: gps_hdop (0.8 to 1.8)
        7: comm_rssi (-40 to -75 dBm)
        """
        rng = np.random.default_rng(self.random_state)
        n_samples = 1500

        # Generate realistic nominal distributions
        bat_volts = rng.uniform(14.2, 16.8, n_samples)
        bat_pct = rng.uniform(30.0, 100.0, n_samples)
        alt = rng.uniform(15.0, 60.0, n_samples)
        h_speed = rng.uniform(0.0, 11.0, n_samples)
        v_speed = rng.uniform(-1.5, 2.0, n_samples)
        accel = rng.uniform(0.1, 2.2, n_samples)
        hdop = rng.uniform(0.8, 1.6, n_samples)
        rssi = rng.uniform(-75.0, -40.0, n_samples)

        X_nominal = np.column_stack([
            bat_volts,
            bat_pct,
            alt,
            h_speed,
            v_speed,
            accel,
            hdop,
            rssi,
        ])

        # Train model with single thread to avoid OpenMP lock contention
        self.model = IsolationForest(
            n_estimators=30,
            contamination=self.contamination,
            random_state=self.random_state,
            n_jobs=1,
        )
        self.model.fit(X_nominal)
        self.is_trained = True

    def extract_features(self, drone_data: Dict[str, Any]) -> np.ndarray:
        """Extracts the 8-dimensional feature vector from telemetry."""
        total_accel = np.sqrt(
            drone_data.get("ax", 0.0) ** 2 +
            drone_data.get("ay", 0.0) ** 2 +
            drone_data.get("az", 0.0) ** 2
        )
        features = np.array([
            drone_data.get("battery_voltage", 15.0),
            drone_data.get("battery_percentage", 80.0),
            drone_data.get("z", 30.0),
            drone_data.get("horizontal_speed", 5.0),
            drone_data.get("vz", 0.0),
            total_accel,
            drone_data.get("gps_hdop", 1.0),
            drone_data.get("comm_rssi_dbm", -50.0),
        ]).reshape(1, -1)
        return features

    def score(self, drone_data: Dict[str, Any]) -> Tuple[bool, float]:
        """
        Evaluates telemetry using Isolation Forest.
        Returns:
            is_anomaly: True if outlier detected.
            normalized_score: Anomaly score between 0.0 (nominal) and 1.0 (severe anomaly).
        """
        if not self.is_trained or self.model is None:
            return False, 0.0

        features = self.extract_features(drone_data)
        # Decision function: lower values mean more anomalous (negative = outlier)
        dec_func = self.model.decision_function(features)[0]
        # Prediction: -1 for outlier, 1 for inlier
        pred = self.model.predict(features)[0]

        is_anomaly = bool(pred == -1)
        # Normalize decision function to [0, 1] range
        # Typical decision function ranges from -0.3 (deep anomaly) to +0.25 (typical)
        score_norm = max(0.0, min(1.0, (0.25 - float(dec_func)) / 0.55))

        return is_anomaly, round(score_norm, 3)
