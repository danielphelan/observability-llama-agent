"""
Data models for reports
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum


class ReportType(str, Enum):
    """Report types"""
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


class HealthStatus(str, Enum):
    """System health status"""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


@dataclass
class MetricSummary:
    """Summary of a metric"""
    metric_name: str
    current_value: float
    average_value: float
    min_value: float
    max_value: float
    p95_value: Optional[float] = None
    p99_value: Optional[float] = None
    trend: Optional[str] = None  # "increasing", "decreasing", "stable"
    unit: Optional[str] = None


@dataclass
class AnomalyReport:
    """Anomaly in a report"""
    timestamp: str
    metric_name: str
    value: float
    threshold: float
    severity: str
    description: str
    host: Optional[str] = None
    service: Optional[str] = None
    correlated_events: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class CostRecommendationReport:
    """Cost optimization recommendation"""
    resource_type: str
    resource_id: str
    recommendation_type: str
    current_cost: float
    potential_savings: float
    description: str
    priority: str
    action_required: str


@dataclass
class DailyHealthReport:
    """Daily health analysis report"""
    date: str
    overall_health_score: int  # 0-100
    overall_health_status: HealthStatus
    anomalies: List[AnomalyReport] = field(default_factory=list)
    top_errors: List[Dict[str, Any]] = field(default_factory=list)
    metrics_summary: Dict[str, MetricSummary] = field(default_factory=dict)
    deployment_correlations: List[Dict[str, Any]] = field(default_factory=list)
    key_findings: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)


@dataclass
class WeeklyReport:
    """Weekly summary report"""
    week_start: str
    week_end: str
    overall_health_trend: str  # "improving", "declining", "stable"
    total_anomalies: int
    critical_incidents: int
    average_health_score: float
    daily_summaries: List[DailyHealthReport] = field(default_factory=list)
    recurring_issues: List[Dict[str, Any]] = field(default_factory=list)
    cost_optimization_summary: Dict[str, Any] = field(default_factory=dict)
    top_services_by_errors: List[Dict[str, Any]] = field(default_factory=list)
    performance_trends: Dict[str, Any] = field(default_factory=dict)
    executive_summary: str = ""
    recommendations: List[str] = field(default_factory=list)


@dataclass
class CapacityForecast:
    """Capacity forecast for a resource"""
    resource_type: str
    resource_id: str
    metric_name: str
    current_utilization: float
    forecasted_utilization: Dict[str, float]  # {date: utilization}
    projected_exhaustion_date: Optional[str] = None
    weeks_until_exhaustion: Optional[int] = None
    recommended_action: Optional[str] = None


@dataclass
class MonthlyCapacityReport:
    """Monthly capacity planning report"""
    month: str
    year: int
    forecast_period_weeks: int
    capacity_forecasts: List[CapacityForecast] = field(default_factory=list)
    growth_trends: Dict[str, Any] = field(default_factory=dict)
    scaling_recommendations: List[Dict[str, Any]] = field(default_factory=list)
    budget_projections: Dict[str, Any] = field(default_factory=dict)
    executive_summary: str = ""
