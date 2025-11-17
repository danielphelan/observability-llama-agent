"""
Anomaly Detection Engine
Implements both static threshold-based and dynamic ML-based anomaly detection.
"""

import os
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.seasonal import seasonal_decompose
import yaml
import structlog

logger = structlog.get_logger(__name__)


class AnomalySeverity(str, Enum):
    """Anomaly severity levels"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class Anomaly:
    """Represents a detected anomaly"""
    timestamp: datetime
    metric_name: str
    value: float
    threshold: float
    severity: AnomalySeverity
    detection_method: str  # "static" or "dynamic"
    host: Optional[str] = None
    service: Optional[str] = None
    description: Optional[str] = None
    baseline_value: Optional[float] = None
    deviation_percentage: Optional[float] = None


class AnomalyDetector:
    """Main anomaly detection engine"""

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize anomaly detector

        Args:
            config_path: Path to anomaly detection configuration file
        """
        if config_path is None:
            config_path = os.path.join(
                os.path.dirname(__file__),
                "../../config/anomaly_detection.yaml"
            )

        with open(config_path, "r") as f:
            self.config = yaml.safe_load(f)

        self.static_thresholds = self.config["static_thresholds"]
        self.dynamic_config = self.config["dynamic_anomaly_detection"]

        logger.info("anomaly_detector_initialized", config_path=config_path)

    def detect_static_anomalies(
        self,
        metric_name: str,
        points: List[Tuple[float, float]],
        host: Optional[str] = None,
        service: Optional[str] = None,
    ) -> List[Anomaly]:
        """
        Detect anomalies using static thresholds

        Args:
            metric_name: Name of the metric
            points: List of (timestamp, value) tuples
            host: Host name (optional)
            service: Service name (optional)

        Returns:
            List of detected anomalies
        """
        anomalies = []

        if metric_name not in self.static_thresholds:
            logger.debug("no_static_threshold_defined", metric=metric_name)
            return anomalies

        threshold_config = self.static_thresholds[metric_name]
        warning_threshold = threshold_config.get("warning")
        critical_threshold = threshold_config.get("critical")
        evaluation_window = threshold_config.get("evaluation_window_minutes", 0)

        # Convert points to DataFrame for easier analysis
        df = pd.DataFrame(points, columns=["timestamp", "value"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s")

        # For metrics like request_success_rate, we need to check if value is BELOW threshold
        inverted_metrics = ["request_success_rate"]
        is_inverted = metric_name in inverted_metrics

        if evaluation_window > 0:
            # Check if threshold is exceeded for the entire window
            window_end = df["timestamp"].max()
            window_start = window_end - pd.Timedelta(minutes=evaluation_window)
            window_df = df[df["timestamp"] >= window_start]

            if len(window_df) == 0:
                return anomalies

            # Check if ALL values in window exceed threshold
            if is_inverted:
                exceeds_warning = (window_df["value"] < warning_threshold).all()
                exceeds_critical = (window_df["value"] < critical_threshold).all()
            else:
                exceeds_warning = (window_df["value"] > warning_threshold).all()
                exceeds_critical = (window_df["value"] > critical_threshold).all()

            if exceeds_critical:
                anomalies.append(Anomaly(
                    timestamp=window_end,
                    metric_name=metric_name,
                    value=window_df["value"].iloc[-1],
                    threshold=critical_threshold,
                    severity=AnomalySeverity.CRITICAL,
                    detection_method="static",
                    host=host,
                    service=service,
                    description=f"{metric_name} {'below' if is_inverted else 'exceeded'} "
                                f"critical threshold for {evaluation_window} minutes",
                ))
            elif exceeds_warning:
                anomalies.append(Anomaly(
                    timestamp=window_end,
                    metric_name=metric_name,
                    value=window_df["value"].iloc[-1],
                    threshold=warning_threshold,
                    severity=AnomalySeverity.WARNING,
                    detection_method="static",
                    host=host,
                    service=service,
                    description=f"{metric_name} {'below' if is_inverted else 'exceeded'} "
                                f"warning threshold for {evaluation_window} minutes",
                ))
        else:
            # Check current value only
            current_value = df["value"].iloc[-1]
            current_timestamp = df["timestamp"].iloc[-1]

            if is_inverted:
                if current_value < critical_threshold:
                    severity = AnomalySeverity.CRITICAL
                    threshold = critical_threshold
                elif current_value < warning_threshold:
                    severity = AnomalySeverity.WARNING
                    threshold = warning_threshold
                else:
                    return anomalies
            else:
                if current_value > critical_threshold:
                    severity = AnomalySeverity.CRITICAL
                    threshold = critical_threshold
                elif current_value > warning_threshold:
                    severity = AnomalySeverity.WARNING
                    threshold = warning_threshold
                else:
                    return anomalies

            anomalies.append(Anomaly(
                timestamp=current_timestamp,
                metric_name=metric_name,
                value=current_value,
                threshold=threshold,
                severity=severity,
                detection_method="static",
                host=host,
                service=service,
                description=f"{metric_name} {'below' if is_inverted else 'at'} {severity.value} threshold",
            ))

        logger.info(
            "static_anomalies_detected",
            metric=metric_name,
            count=len(anomalies),
            host=host,
            service=service,
        )

        return anomalies

    def detect_dynamic_anomalies(
        self,
        metric_name: str,
        points: List[Tuple[float, float]],
        host: Optional[str] = None,
        service: Optional[str] = None,
    ) -> List[Anomaly]:
        """
        Detect anomalies using dynamic ML-based methods

        Args:
            metric_name: Name of the metric
            points: List of (timestamp, value) tuples
            host: Host name (optional)
            service: Service name (optional)

        Returns:
            List of detected anomalies
        """
        anomalies = []

        if metric_name not in self.dynamic_config.get("metrics", []):
            logger.debug("metric_not_configured_for_dynamic_detection", metric=metric_name)
            return anomalies

        # Convert to DataFrame
        df = pd.DataFrame(points, columns=["timestamp", "value"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s")
        df.set_index("timestamp", inplace=True)

        min_history_days = self.dynamic_config.get("min_history_days", 14)
        required_points = min_history_days * 24  # Assuming hourly data

        if len(df) < required_points:
            logger.warning(
                "insufficient_history_for_dynamic_detection",
                metric=metric_name,
                points=len(df),
                required=required_points,
            )
            return anomalies

        try:
            # Use statistical method (Z-score based)
            anomalies = self._detect_statistical_anomalies(
                df, metric_name, host, service
            )

            # If enough data, also try seasonal decomposition
            seasonality_period = self.dynamic_config.get("seasonality_period", 168)
            if len(df) >= seasonality_period * 2:
                seasonal_anomalies = self._detect_seasonal_anomalies(
                    df, metric_name, host, service
                )
                # Merge anomalies, preferring seasonal detection
                anomalies = self._merge_anomalies(anomalies, seasonal_anomalies)

        except Exception as e:
            logger.error(
                "dynamic_anomaly_detection_failed",
                metric=metric_name,
                error=str(e),
            )

        return anomalies

    def _detect_statistical_anomalies(
        self,
        df: pd.DataFrame,
        metric_name: str,
        host: Optional[str],
        service: Optional[str],
    ) -> List[Anomaly]:
        """Detect anomalies using Z-score method"""
        anomalies = []

        confidence_interval = self.dynamic_config.get("confidence_interval", 0.95)
        z_threshold = stats.norm.ppf((1 + confidence_interval) / 2)

        # Calculate rolling statistics (7-day window)
        window_size = min(168, len(df) // 2)  # 7 days in hours, or half the data
        rolling_mean = df["value"].rolling(window=window_size).mean()
        rolling_std = df["value"].rolling(window=window_size).std()

        # Calculate Z-scores
        z_scores = (df["value"] - rolling_mean) / rolling_std

        # Find consecutive anomalies
        consecutive_threshold = self.dynamic_config.get("alert_on_consecutive_anomalies", 3)
        anomaly_mask = np.abs(z_scores) > z_threshold

        consecutive_count = 0
        for idx, (timestamp, row) in enumerate(df.iterrows()):
            if anomaly_mask.iloc[idx]:
                consecutive_count += 1
                if consecutive_count >= consecutive_threshold:
                    # This is an anomaly
                    value = row["value"]
                    baseline = rolling_mean.iloc[idx]
                    deviation = ((value - baseline) / baseline) * 100 if baseline != 0 else 0

                    anomalies.append(Anomaly(
                        timestamp=timestamp,
                        metric_name=metric_name,
                        value=value,
                        threshold=baseline + (z_threshold * rolling_std.iloc[idx]),
                        severity=AnomalySeverity.WARNING,
                        detection_method="dynamic_statistical",
                        host=host,
                        service=service,
                        description=f"Statistical anomaly detected (Z-score: {z_scores.iloc[idx]:.2f})",
                        baseline_value=baseline,
                        deviation_percentage=deviation,
                    ))
                    consecutive_count = 0  # Reset after detection
            else:
                consecutive_count = 0

        return anomalies

    def _detect_seasonal_anomalies(
        self,
        df: pd.DataFrame,
        metric_name: str,
        host: Optional[str],
        service: Optional[str],
    ) -> List[Anomaly]:
        """Detect anomalies using seasonal decomposition"""
        anomalies = []

        try:
            period = self.dynamic_config.get("seasonality_period", 168)

            # Perform seasonal decomposition
            decomposition = seasonal_decompose(
                df["value"],
                model="additive",
                period=period,
                extrapolate_trend="freq",
            )

            # Residuals represent anomalies
            residuals = decomposition.resid
            residual_std = residuals.std()
            residual_mean = residuals.mean()

            confidence_interval = self.dynamic_config.get("confidence_interval", 0.95)
            z_threshold = stats.norm.ppf((1 + confidence_interval) / 2)
            threshold = residual_mean + (z_threshold * residual_std)

            # Find anomalies in residuals
            consecutive_threshold = self.dynamic_config.get("alert_on_consecutive_anomalies", 3)
            consecutive_count = 0

            for timestamp, residual in residuals.items():
                if pd.notna(residual) and abs(residual - residual_mean) > z_threshold * residual_std:
                    consecutive_count += 1
                    if consecutive_count >= consecutive_threshold:
                        value = df.loc[timestamp, "value"]
                        baseline = decomposition.trend.loc[timestamp] + decomposition.seasonal.loc[timestamp]
                        deviation = ((value - baseline) / baseline) * 100 if baseline != 0 else 0

                        anomalies.append(Anomaly(
                            timestamp=timestamp,
                            metric_name=metric_name,
                            value=value,
                            threshold=threshold,
                            severity=AnomalySeverity.WARNING,
                            detection_method="dynamic_seasonal",
                            host=host,
                            service=service,
                            description="Seasonal anomaly detected",
                            baseline_value=baseline,
                            deviation_percentage=deviation,
                        ))
                        consecutive_count = 0
                else:
                    consecutive_count = 0

        except Exception as e:
            logger.error("seasonal_decomposition_failed", error=str(e))

        return anomalies

    def _merge_anomalies(
        self,
        anomalies1: List[Anomaly],
        anomalies2: List[Anomaly],
    ) -> List[Anomaly]:
        """Merge two lists of anomalies, removing duplicates"""
        # Prefer seasonal anomalies over statistical ones
        merged = list(anomalies2)

        # Add statistical anomalies that don't overlap with seasonal ones
        seasonal_timestamps = {a.timestamp for a in anomalies2}

        for anomaly in anomalies1:
            if anomaly.timestamp not in seasonal_timestamps:
                merged.append(anomaly)

        return sorted(merged, key=lambda x: x.timestamp)

    def calculate_baseline(
        self,
        points: List[Tuple[float, float]],
        window_days: int = 7,
    ) -> Dict[str, float]:
        """
        Calculate baseline statistics for a metric

        Args:
            points: List of (timestamp, value) tuples
            window_days: Number of days to use for baseline

        Returns:
            Baseline statistics
        """
        df = pd.DataFrame(points, columns=["timestamp", "value"])
        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="s")

        # Filter to baseline window
        end_time = df["timestamp"].max()
        start_time = end_time - pd.Timedelta(days=window_days)
        baseline_df = df[df["timestamp"] >= start_time]

        if len(baseline_df) == 0:
            return {
                "mean": 0,
                "median": 0,
                "std": 0,
                "min": 0,
                "max": 0,
                "p95": 0,
                "p99": 0,
            }

        return {
            "mean": baseline_df["value"].mean(),
            "median": baseline_df["value"].median(),
            "std": baseline_df["value"].std(),
            "min": baseline_df["value"].min(),
            "max": baseline_df["value"].max(),
            "p95": baseline_df["value"].quantile(0.95),
            "p99": baseline_df["value"].quantile(0.99),
        }
