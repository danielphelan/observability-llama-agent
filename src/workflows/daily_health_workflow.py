"""
Daily Health Analysis Workflow
Analyzes the last 24 hours of system health.
"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import asyncio

import structlog

from ..mcp_servers import DatadogMCPServer, ELKMCPServer, GitHubMCPServer
from ..utils.anomaly_detector import AnomalyDetector, AnomalySeverity
from ..models.report_models import (
    DailyHealthReport,
    HealthStatus,
    MetricSummary,
    AnomalyReport,
)

logger = structlog.get_logger(__name__)


class DailyHealthWorkflow:
    """Daily health analysis workflow"""

    def __init__(
        self,
        datadog_server: DatadogMCPServer,
        elk_server: ELKMCPServer,
        github_server: GitHubMCPServer,
        anomaly_detector: AnomalyDetector,
    ):
        """
        Initialize daily health workflow

        Args:
            datadog_server: Datadog MCP server instance
            elk_server: ELK MCP server instance
            github_server: GitHub MCP server instance
            anomaly_detector: Anomaly detector instance
        """
        self.datadog = datadog_server
        self.elk = elk_server
        self.github = github_server
        self.anomaly_detector = anomaly_detector

        logger.info("daily_health_workflow_initialized")

    async def run(
        self,
        lookback_hours: int = 24,
        github_repos: Optional[List[str]] = None,
    ) -> DailyHealthReport:
        """
        Run daily health analysis

        Args:
            lookback_hours: Hours to analyze
            github_repos: List of GitHub repositories to check for deployments

        Returns:
            Daily health report
        """
        logger.info("daily_health_workflow_started", lookback_hours=lookback_hours)

        try:
            # Gather data in parallel
            metrics_data, logs_data, deployments_data = await asyncio.gather(
                self._gather_metrics(lookback_hours),
                self._gather_logs(lookback_hours),
                self._gather_deployments(lookback_hours, github_repos or []),
                return_exceptions=True,
            )

            # Handle errors in data gathering
            if isinstance(metrics_data, Exception):
                logger.error("metrics_gathering_failed", error=str(metrics_data))
                metrics_data = {}

            if isinstance(logs_data, Exception):
                logger.error("logs_gathering_failed", error=str(logs_data))
                logs_data = {}

            if isinstance(deployments_data, Exception):
                logger.error("deployments_gathering_failed", error=str(deployments_data))
                deployments_data = []

            # Detect anomalies
            anomalies = await self._detect_anomalies(metrics_data)

            # Correlate anomalies with deployments
            correlations = await self._correlate_with_deployments(
                anomalies, deployments_data
            )

            # Calculate health score
            health_score = self._calculate_health_score(
                anomalies, logs_data.get("errors", [])
            )

            # Determine health status
            health_status = self._determine_health_status(health_score, anomalies)

            # Generate metrics summary
            metrics_summary = self._generate_metrics_summary(metrics_data)

            # Extract key findings
            key_findings = self._extract_key_findings(
                anomalies, logs_data, deployments_data, health_score
            )

            # Generate recommendations
            recommendations = self._generate_recommendations(
                anomalies, logs_data, correlations
            )

            # Create report
            report = DailyHealthReport(
                date=datetime.now().strftime("%Y-%m-%d"),
                overall_health_score=health_score,
                overall_health_status=health_status,
                anomalies=[self._convert_anomaly_to_report(a) for a in anomalies],
                top_errors=logs_data.get("top_errors", []),
                metrics_summary=metrics_summary,
                deployment_correlations=correlations,
                key_findings=key_findings,
                recommendations=recommendations,
            )

            logger.info(
                "daily_health_workflow_completed",
                health_score=health_score,
                anomalies=len(anomalies),
            )

            return report

        except Exception as e:
            logger.error("daily_health_workflow_failed", error=str(e))
            raise

    async def _gather_metrics(self, lookback_hours: int) -> Dict[str, Any]:
        """Gather metrics from Datadog"""
        try:
            infrastructure = await self.datadog.get_infrastructure_metrics(lookback_hours)
            application = await self.datadog.get_application_metrics(lookback_hours=lookback_hours)
            aws = await self.datadog.get_aws_metrics(lookback_hours)

            return {
                "infrastructure": infrastructure,
                "application": application,
                "aws": aws,
            }

        except Exception as e:
            logger.error("metrics_gathering_failed", error=str(e))
            raise

    async def _gather_logs(self, lookback_hours: int) -> Dict[str, Any]:
        """Gather logs from ELK"""
        try:
            errors = await self.elk.search_error_logs(lookback_hours)
            exceptions = await self.elk.search_exceptions(lookback_hours)
            performance = await self.elk.search_performance_issues(lookback_hours)

            return {
                "errors": errors,
                "exceptions": exceptions,
                "performance": performance,
                "top_errors": self._extract_top_errors(errors, exceptions),
            }

        except Exception as e:
            logger.error("logs_gathering_failed", error=str(e))
            raise

    async def _gather_deployments(
        self, lookback_hours: int, repos: List[str]
    ) -> List[Dict[str, Any]]:
        """Gather deployment information from GitHub"""
        all_deployments = []

        try:
            for repo in repos:
                try:
                    deployments = await self.github.get_recent_deployments(
                        repo, lookback_hours
                    )
                    all_deployments.extend(deployments)
                except Exception as e:
                    logger.error("deployment_fetch_failed", repo=repo, error=str(e))

            return all_deployments

        except Exception as e:
            logger.error("deployments_gathering_failed", error=str(e))
            return []

    async def _detect_anomalies(self, metrics_data: Dict[str, Any]) -> List[Any]:
        """Detect anomalies in metrics"""
        all_anomalies = []

        try:
            # Check infrastructure metrics
            for metric_name, metric_data in metrics_data.get("infrastructure", {}).items():
                if isinstance(metric_data, dict) and "series" in metric_data:
                    for series in metric_data["series"]:
                        points = series.get("points", [])
                        if points:
                            # Try static detection
                            anomalies = self.anomaly_detector.detect_static_anomalies(
                                metric_name,
                                points,
                                host=series.get("scope"),
                            )
                            all_anomalies.extend(anomalies)

                            # Try dynamic detection
                            dynamic_anomalies = self.anomaly_detector.detect_dynamic_anomalies(
                                metric_name,
                                points,
                                host=series.get("scope"),
                            )
                            all_anomalies.extend(dynamic_anomalies)

            # Check application metrics
            for metric_name, metric_data in metrics_data.get("application", {}).items():
                if isinstance(metric_data, dict) and "series" in metric_data:
                    for series in metric_data["series"]:
                        points = series.get("points", [])
                        if points:
                            anomalies = self.anomaly_detector.detect_static_anomalies(
                                metric_name,
                                points,
                                service=series.get("scope"),
                            )
                            all_anomalies.extend(anomalies)

        except Exception as e:
            logger.error("anomaly_detection_failed", error=str(e))

        return all_anomalies

    async def _correlate_with_deployments(
        self, anomalies: List[Any], deployments: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Correlate anomalies with deployments"""
        correlations = []

        try:
            for anomaly in anomalies:
                anomaly_time = anomaly.timestamp

                # Find deployments within 30 minutes before the anomaly
                for deployment in deployments:
                    deploy_time = datetime.fromisoformat(deployment["created_at"])

                    time_diff = (anomaly_time - deploy_time).total_seconds() / 60  # minutes

                    if 0 <= time_diff <= 30:  # Within 30 minutes
                        correlations.append({
                            "anomaly": {
                                "metric": anomaly.metric_name,
                                "timestamp": anomaly.timestamp.isoformat(),
                                "severity": anomaly.severity.value,
                            },
                            "deployment": deployment,
                            "time_diff_minutes": time_diff,
                        })

        except Exception as e:
            logger.error("correlation_failed", error=str(e))

        return correlations

    def _calculate_health_score(
        self, anomalies: List[Any], errors: Dict[str, Any]
    ) -> int:
        """Calculate overall health score (0-100)"""
        score = 100

        # Deduct for anomalies
        for anomaly in anomalies:
            if anomaly.severity == AnomalySeverity.CRITICAL:
                score -= 15
            elif anomaly.severity == AnomalySeverity.WARNING:
                score -= 5

        # Deduct for errors
        total_errors = errors.get("total_errors", 0)
        if total_errors > 1000:
            score -= 20
        elif total_errors > 100:
            score -= 10
        elif total_errors > 10:
            score -= 5

        return max(0, score)

    def _determine_health_status(
        self, health_score: int, anomalies: List[Any]
    ) -> HealthStatus:
        """Determine health status based on score and anomalies"""
        has_critical = any(
            a.severity == AnomalySeverity.CRITICAL for a in anomalies
        )

        if has_critical or health_score < 50:
            return HealthStatus.CRITICAL
        elif health_score < 80:
            return HealthStatus.WARNING
        else:
            return HealthStatus.HEALTHY

    def _generate_metrics_summary(
        self, metrics_data: Dict[str, Any]
    ) -> Dict[str, MetricSummary]:
        """Generate summary of key metrics"""
        summary = {}

        # Summarize infrastructure metrics
        for metric_name, metric_data in metrics_data.get("infrastructure", {}).items():
            if isinstance(metric_data, dict) and "series" in metric_data:
                for series in metric_data["series"]:
                    points = series.get("points", [])
                    if points:
                        stats = self.datadog.calculate_statistics(points)
                        summary[metric_name] = MetricSummary(
                            metric_name=metric_name,
                            current_value=stats["current"],
                            average_value=stats["avg"],
                            min_value=stats["min"],
                            max_value=stats["max"],
                        )
                        break  # Only first series for summary

        return summary

    def _extract_top_errors(
        self, errors: Dict[str, Any], exceptions: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Extract top errors from logs"""
        top_errors = []

        # From error logs
        for error_service in errors.get("errors_by_service", [])[:5]:
            top_errors.append({
                "service": error_service["service"],
                "error_type": "ERROR",
                "count": error_service["count"],
            })

        # From exceptions
        for exception in exceptions.get("exception_types", [])[:5]:
            top_errors.append({
                "service": "Unknown",
                "error_type": exception["type"],
                "count": exception["count"],
            })

        return sorted(top_errors, key=lambda x: x["count"], reverse=True)[:10]

    def _extract_key_findings(
        self,
        anomalies: List[Any],
        logs_data: Dict[str, Any],
        deployments: List[Dict[str, Any]],
        health_score: int,
    ) -> List[str]:
        """Extract key findings"""
        findings = []

        findings.append(f"System health score: {health_score}/100")

        if anomalies:
            critical_count = sum(
                1 for a in anomalies if a.severity == AnomalySeverity.CRITICAL
            )
            if critical_count > 0:
                findings.append(f"{critical_count} critical anomalies detected")

        total_errors = logs_data.get("errors", {}).get("total_errors", 0)
        if total_errors > 0:
            findings.append(f"{total_errors} errors logged in the past 24 hours")

        if deployments:
            findings.append(f"{len(deployments)} deployments in the past 24 hours")

        return findings

    def _generate_recommendations(
        self,
        anomalies: List[Any],
        logs_data: Dict[str, Any],
        correlations: List[Dict[str, Any]],
    ) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = []

        if correlations:
            recommendations.append(
                f"Investigate {len(correlations)} anomalies correlated with recent deployments"
            )

        critical_anomalies = [
            a for a in anomalies if a.severity == AnomalySeverity.CRITICAL
        ]
        if critical_anomalies:
            recommendations.append(
                f"Address {len(critical_anomalies)} critical anomalies immediately"
            )

        return recommendations

    def _convert_anomaly_to_report(self, anomaly: Any) -> AnomalyReport:
        """Convert Anomaly object to AnomalyReport"""
        return AnomalyReport(
            timestamp=anomaly.timestamp.isoformat(),
            metric_name=anomaly.metric_name,
            value=anomaly.value,
            threshold=anomaly.threshold,
            severity=anomaly.severity.value,
            description=anomaly.description or "",
            host=anomaly.host,
            service=anomaly.service,
        )
