"""
Report Generation Engine
Generates formatted reports for daily, weekly, and monthly analysis.
"""

import os
from typing import Dict, List, Any, Optional
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
import structlog

from ..models.report_models import (
    DailyHealthReport,
    WeeklyReport,
    MonthlyCapacityReport,
    ReportType,
)

logger = structlog.get_logger(__name__)


class ReportGenerator:
    """Report generation engine"""

    def __init__(self, template_dir: Optional[str] = None, output_dir: Optional[str] = None):
        """
        Initialize report generator

        Args:
            template_dir: Directory containing report templates
            output_dir: Directory to save generated reports
        """
        if template_dir is None:
            template_dir = os.path.join(
                os.path.dirname(__file__),
                "../../templates",
            )

        if output_dir is None:
            output_dir = os.getenv("REPORT_OUTPUT_DIR", "./reports")

        self.template_dir = template_dir
        self.output_dir = output_dir

        # Create output directory if it doesn't exist
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)

        # Initialize Jinja2 environment
        self.jinja_env = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=select_autoescape(["html", "xml"]),
        )

        logger.info(
            "report_generator_initialized",
            template_dir=template_dir,
            output_dir=output_dir,
        )

    def generate_daily_report(
        self,
        report_data: DailyHealthReport,
        format: str = "markdown",
    ) -> str:
        """
        Generate daily health report

        Args:
            report_data: Daily health report data
            format: Output format ("markdown", "html", "json")

        Returns:
            Path to generated report
        """
        try:
            if format == "markdown":
                content = self._generate_daily_markdown(report_data)
                extension = "md"
            elif format == "html":
                content = self._generate_daily_html(report_data)
                extension = "html"
            elif format == "json":
                import json
                from dataclasses import asdict
                content = json.dumps(asdict(report_data), indent=2)
                extension = "json"
            else:
                raise ValueError(f"Unsupported format: {format}")

            # Save report
            filename = f"daily_health_{report_data.date}.{extension}"
            output_path = os.path.join(self.output_dir, filename)

            with open(output_path, "w") as f:
                f.write(content)

            logger.info("daily_report_generated", path=output_path, format=format)

            return output_path

        except Exception as e:
            logger.error("daily_report_generation_failed", error=str(e))
            raise

    def generate_weekly_report(
        self,
        report_data: WeeklyReport,
        format: str = "markdown",
    ) -> str:
        """
        Generate weekly summary report

        Args:
            report_data: Weekly report data
            format: Output format ("markdown", "html", "json")

        Returns:
            Path to generated report
        """
        try:
            if format == "markdown":
                content = self._generate_weekly_markdown(report_data)
                extension = "md"
            elif format == "html":
                content = self._generate_weekly_html(report_data)
                extension = "html"
            elif format == "json":
                import json
                from dataclasses import asdict
                content = json.dumps(asdict(report_data), indent=2)
                extension = "json"
            else:
                raise ValueError(f"Unsupported format: {format}")

            # Save report
            filename = f"weekly_report_{report_data.week_start}_to_{report_data.week_end}.{extension}"
            output_path = os.path.join(self.output_dir, filename)

            with open(output_path, "w") as f:
                f.write(content)

            logger.info("weekly_report_generated", path=output_path, format=format)

            return output_path

        except Exception as e:
            logger.error("weekly_report_generation_failed", error=str(e))
            raise

    def generate_monthly_report(
        self,
        report_data: MonthlyCapacityReport,
        format: str = "markdown",
    ) -> str:
        """
        Generate monthly capacity planning report

        Args:
            report_data: Monthly capacity report data
            format: Output format ("markdown", "html", "json")

        Returns:
            Path to generated report
        """
        try:
            if format == "markdown":
                content = self._generate_monthly_markdown(report_data)
                extension = "md"
            elif format == "html":
                content = self._generate_monthly_html(report_data)
                extension = "html"
            elif format == "json":
                import json
                from dataclasses import asdict
                content = json.dumps(asdict(report_data), indent=2)
                extension = "json"
            else:
                raise ValueError(f"Unsupported format: {format}")

            # Save report
            filename = f"monthly_capacity_{report_data.year}_{report_data.month}.{extension}"
            output_path = os.path.join(self.output_dir, filename)

            with open(output_path, "w") as f:
                f.write(content)

            logger.info("monthly_report_generated", path=output_path, format=format)

            return output_path

        except Exception as e:
            logger.error("monthly_report_generation_failed", error=str(e))
            raise

    def _generate_daily_markdown(self, report: DailyHealthReport) -> str:
        """Generate daily report in Markdown format"""
        md = f"""# Daily Health Report - {report.date}

## Overall Health
- **Status**: {report.overall_health_status.value.upper()}
- **Health Score**: {report.overall_health_score}/100

## Key Findings
"""
        for finding in report.key_findings:
            md += f"- {finding}\n"

        md += "\n## Anomalies Detected\n\n"
        if report.anomalies:
            for anomaly in report.anomalies:
                md += f"""### {anomaly.metric_name} - {anomaly.severity.upper()}
- **Timestamp**: {anomaly.timestamp}
- **Value**: {anomaly.value:.2f} (Threshold: {anomaly.threshold:.2f})
- **Description**: {anomaly.description}
"""
                if anomaly.host:
                    md += f"- **Host**: {anomaly.host}\n"
                if anomaly.service:
                    md += f"- **Service**: {anomaly.service}\n"
                md += "\n"
        else:
            md += "No anomalies detected.\n\n"

        md += "## Top Errors\n\n"
        if report.top_errors:
            for error in report.top_errors[:10]:
                md += f"- **{error.get('service', 'Unknown')}**: {error.get('error_type', 'Unknown')} ({error.get('count', 0)} occurrences)\n"
        else:
            md += "No errors detected.\n"

        md += "\n## Metrics Summary\n\n"
        for metric_name, metric in report.metrics_summary.items():
            md += f"""### {metric_name}
- Current: {metric.current_value:.2f}
- Average: {metric.average_value:.2f}
- Min/Max: {metric.min_value:.2f} / {metric.max_value:.2f}
"""
            if metric.trend:
                md += f"- Trend: {metric.trend}\n"
            md += "\n"

        md += "## Deployment Correlations\n\n"
        if report.deployment_correlations:
            for correlation in report.deployment_correlations:
                md += f"- **{correlation.get('service', 'Unknown')}**: Deployed at {correlation.get('timestamp', 'Unknown')}\n"
        else:
            md += "No deployment correlations found.\n"

        md += "\n## Recommendations\n\n"
        for recommendation in report.recommendations:
            md += f"- {recommendation}\n"

        return md

    def _generate_daily_html(self, report: DailyHealthReport) -> str:
        """Generate daily report in HTML format"""
        # This would use a Jinja2 template in production
        return f"<html><body><h1>Daily Health Report - {report.date}</h1></body></html>"

    def _generate_weekly_markdown(self, report: WeeklyReport) -> str:
        """Generate weekly report in Markdown format"""
        md = f"""# Weekly Report - {report.week_start} to {report.week_end}

## Executive Summary
{report.executive_summary}

## Overview
- **Health Trend**: {report.overall_health_trend}
- **Average Health Score**: {report.average_health_score:.1f}/100
- **Total Anomalies**: {report.total_anomalies}
- **Critical Incidents**: {report.critical_incidents}

## Recurring Issues
"""
        if report.recurring_issues:
            for issue in report.recurring_issues:
                md += f"- {issue.get('description', 'Unknown')} (Occurred {issue.get('occurrences', 0)} times)\n"
        else:
            md += "No recurring issues detected.\n"

        md += "\n## Cost Optimization Summary\n"
        if report.cost_optimization_summary:
            total_savings = report.cost_optimization_summary.get("total_potential_savings", 0)
            md += f"- **Potential Monthly Savings**: ${total_savings:.2f}\n"
            md += f"- **Recommendations**: {len(report.cost_optimization_summary.get('recommendations', []))}\n"

        md += "\n## Top Services by Errors\n\n"
        for service_info in report.top_services_by_errors[:5]:
            md += f"- **{service_info.get('service', 'Unknown')}**: {service_info.get('count', 0)} errors\n"

        md += "\n## Performance Trends\n\n"
        for metric, trend_data in report.performance_trends.items():
            md += f"- **{metric}**: {trend_data.get('trend', 'Unknown')}\n"

        md += "\n## Recommendations\n\n"
        for recommendation in report.recommendations:
            md += f"- {recommendation}\n"

        return md

    def _generate_weekly_html(self, report: WeeklyReport) -> str:
        """Generate weekly report in HTML format"""
        return f"<html><body><h1>Weekly Report</h1></body></html>"

    def _generate_monthly_markdown(self, report: MonthlyCapacityReport) -> str:
        """Generate monthly capacity report in Markdown format"""
        md = f"""# Monthly Capacity Planning Report - {report.month} {report.year}

## Executive Summary
{report.executive_summary}

## Forecast Period
- **Weeks**: {report.forecast_period_weeks}

## Capacity Forecasts
"""
        for forecast in report.capacity_forecasts:
            md += f"""### {forecast.resource_type}: {forecast.resource_id}
- **Metric**: {forecast.metric_name}
- **Current Utilization**: {forecast.current_utilization:.2f}%
"""
            if forecast.projected_exhaustion_date:
                md += f"- **Projected Exhaustion**: {forecast.projected_exhaustion_date} ({forecast.weeks_until_exhaustion} weeks)\n"
            if forecast.recommended_action:
                md += f"- **Recommended Action**: {forecast.recommended_action}\n"
            md += "\n"

        md += "## Growth Trends\n\n"
        for resource, trend in report.growth_trends.items():
            md += f"- **{resource}**: {trend.get('description', 'N/A')}\n"

        md += "\n## Scaling Recommendations\n\n"
        for recommendation in report.scaling_recommendations:
            md += f"- {recommendation.get('description', 'N/A')}\n"

        md += "\n## Budget Projections\n\n"
        if report.budget_projections:
            md += f"- **Current Monthly Cost**: ${report.budget_projections.get('current_monthly', 0):.2f}\n"
            md += f"- **Projected Monthly Cost (6 months)**: ${report.budget_projections.get('projected_6_months', 0):.2f}\n"

        return md

    def _generate_monthly_html(self, report: MonthlyCapacityReport) -> str:
        """Generate monthly capacity report in HTML format"""
        return f"<html><body><h1>Monthly Capacity Report</h1></body></html>"
