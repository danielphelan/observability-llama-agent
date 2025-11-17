"""
Weekly Reporting Workflow
Generates weekly summary reports from daily health analyses.
"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import json
import os

import structlog

from ..models.report_models import (
    WeeklyReport,
    DailyHealthReport,
)

logger = structlog.get_logger(__name__)


class WeeklyReportingWorkflow:
    """Weekly reporting workflow"""

    def __init__(self, memory_path: Optional[str] = None):
        """
        Initialize weekly reporting workflow

        Args:
            memory_path: Path to agent memory storage
        """
        self.memory_path = memory_path or os.getenv("AGENT_MEMORY_PATH", "./memory")
        logger.info("weekly_reporting_workflow_initialized", memory_path=self.memory_path)

    async def run(
        self,
        daily_reports: Optional[List[DailyHealthReport]] = None,
    ) -> WeeklyReport:
        """
        Generate weekly report

        Args:
            daily_reports: List of daily health reports (if None, load from memory)

        Returns:
            Weekly report
        """
        logger.info("weekly_reporting_workflow_started")

        try:
            # Load daily reports if not provided
            if daily_reports is None:
                daily_reports = await self._load_daily_reports()

            if not daily_reports:
                logger.warning("no_daily_reports_found")
                return self._create_empty_report()

            # Calculate date range
            week_start = datetime.now() - timedelta(days=7)
            week_end = datetime.now()

            # Analyze trends
            health_trend = self._analyze_health_trend(daily_reports)
            average_score = self._calculate_average_health_score(daily_reports)

            # Identify recurring issues
            recurring_issues = self._identify_recurring_issues(daily_reports)

            # Aggregate anomalies
            total_anomalies = sum(len(r.anomalies) for r in daily_reports)
            critical_incidents = sum(
                len([a for a in r.anomalies if a.severity == "critical"])
                for r in daily_reports
            )

            # Top services by errors
            top_services = self._aggregate_top_services_by_errors(daily_reports)

            # Performance trends
            performance_trends = self._analyze_performance_trends(daily_reports)

            # Generate executive summary
            executive_summary = self._generate_executive_summary(
                health_trend, average_score, total_anomalies, critical_incidents
            )

            # Generate recommendations
            recommendations = self._generate_weekly_recommendations(
                health_trend, recurring_issues, total_anomalies
            )

            report = WeeklyReport(
                week_start=week_start.strftime("%Y-%m-%d"),
                week_end=week_end.strftime("%Y-%m-%d"),
                overall_health_trend=health_trend,
                total_anomalies=total_anomalies,
                critical_incidents=critical_incidents,
                average_health_score=average_score,
                daily_summaries=daily_reports,
                recurring_issues=recurring_issues,
                cost_optimization_summary={},  # Populated by cost analysis
                top_services_by_errors=top_services,
                performance_trends=performance_trends,
                executive_summary=executive_summary,
                recommendations=recommendations,
            )

            logger.info(
                "weekly_reporting_workflow_completed",
                health_trend=health_trend,
                total_anomalies=total_anomalies,
            )

            return report

        except Exception as e:
            logger.error("weekly_reporting_workflow_failed", error=str(e))
            raise

    async def _load_daily_reports(self) -> List[DailyHealthReport]:
        """Load daily reports from memory (last 7 days)"""
        # Placeholder - in production, load from actual storage
        return []

    def _analyze_health_trend(self, daily_reports: List[DailyHealthReport]) -> str:
        """Analyze overall health trend"""
        if len(daily_reports) < 2:
            return "stable"

        scores = [r.overall_health_score for r in daily_reports]
        first_half = sum(scores[: len(scores) // 2]) / (len(scores) // 2)
        second_half = sum(scores[len(scores) // 2 :]) / (len(scores) - len(scores) // 2)

        if second_half > first_half + 10:
            return "improving"
        elif second_half < first_half - 10:
            return "declining"
        else:
            return "stable"

    def _calculate_average_health_score(
        self, daily_reports: List[DailyHealthReport]
    ) -> float:
        """Calculate average health score"""
        if not daily_reports:
            return 0.0

        total = sum(r.overall_health_score for r in daily_reports)
        return total / len(daily_reports)

    def _identify_recurring_issues(
        self, daily_reports: List[DailyHealthReport]
    ) -> List[Dict[str, Any]]:
        """Identify recurring issues across multiple days"""
        # Track anomaly patterns
        metric_anomaly_counts = {}

        for report in daily_reports:
            for anomaly in report.anomalies:
                key = f"{anomaly.metric_name}:{anomaly.host or anomaly.service or 'global'}"
                if key not in metric_anomaly_counts:
                    metric_anomaly_counts[key] = {
                        "metric": anomaly.metric_name,
                        "host": anomaly.host,
                        "service": anomaly.service,
                        "occurrences": 0,
                    }
                metric_anomaly_counts[key]["occurrences"] += 1

        # Filter for recurring (3+ occurrences)
        recurring = [
            {
                **info,
                "description": f"{info['metric']} anomaly on {info.get('host') or info.get('service') or 'multiple hosts'}",
            }
            for info in metric_anomaly_counts.values()
            if info["occurrences"] >= 3
        ]

        return sorted(recurring, key=lambda x: x["occurrences"], reverse=True)

    def _aggregate_top_services_by_errors(
        self, daily_reports: List[DailyHealthReport]
    ) -> List[Dict[str, Any]]:
        """Aggregate top services by error count"""
        service_errors = {}

        for report in daily_reports:
            for error in report.top_errors:
                service = error.get("service", "Unknown")
                count = error.get("count", 0)

                if service not in service_errors:
                    service_errors[service] = 0
                service_errors[service] += count

        return [
            {"service": service, "count": count}
            for service, count in sorted(
                service_errors.items(), key=lambda x: x[1], reverse=True
            )[:10]
        ]

    def _analyze_performance_trends(
        self, daily_reports: List[DailyHealthReport]
    ) -> Dict[str, Any]:
        """Analyze performance trends"""
        trends = {}

        # Track key metrics across days
        for metric_name in ["latency_p95", "error_rate", "cpu_utilization"]:
            values = []
            for report in daily_reports:
                if metric_name in report.metrics_summary:
                    values.append(report.metrics_summary[metric_name].average_value)

            if values:
                if len(values) >= 2:
                    if values[-1] > values[0] * 1.2:
                        trend = "increasing"
                    elif values[-1] < values[0] * 0.8:
                        trend = "decreasing"
                    else:
                        trend = "stable"
                else:
                    trend = "stable"

                trends[metric_name] = {"trend": trend, "values": values}

        return trends

    def _generate_executive_summary(
        self,
        health_trend: str,
        average_score: float,
        total_anomalies: int,
        critical_incidents: int,
    ) -> str:
        """Generate executive summary"""
        summary = f"This week's system health is {health_trend} with an average health score of {average_score:.1f}/100. "

        if critical_incidents > 0:
            summary += f"There were {critical_incidents} critical incidents requiring immediate attention. "

        if total_anomalies > 0:
            summary += f"A total of {total_anomalies} anomalies were detected across all monitored metrics. "
        else:
            summary += "No significant anomalies were detected this week. "

        return summary

    def _generate_weekly_recommendations(
        self, health_trend: str, recurring_issues: List[Dict[str, Any]], total_anomalies: int
    ) -> List[str]:
        """Generate weekly recommendations"""
        recommendations = []

        if health_trend == "declining":
            recommendations.append(
                "System health is declining - prioritize investigation and remediation"
            )

        if recurring_issues:
            recommendations.append(
                f"Address {len(recurring_issues)} recurring issues to improve stability"
            )

        if total_anomalies > 50:
            recommendations.append(
                "High anomaly count detected - review monitoring thresholds and baseline metrics"
            )

        return recommendations

    def _create_empty_report(self) -> WeeklyReport:
        """Create an empty report when no data is available"""
        now = datetime.now()
        return WeeklyReport(
            week_start=(now - timedelta(days=7)).strftime("%Y-%m-%d"),
            week_end=now.strftime("%Y-%m-%d"),
            overall_health_trend="unknown",
            total_anomalies=0,
            critical_incidents=0,
            average_health_score=0.0,
            executive_summary="No data available for this period.",
        )
