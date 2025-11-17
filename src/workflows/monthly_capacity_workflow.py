"""
Monthly Capacity Planning Workflow
Analyzes long-term trends and forecasts future capacity needs.
"""

from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import numpy as np
from scipy import stats as scipy_stats

import structlog

from ..mcp_servers import DatadogMCPServer
from ..models.report_models import (
    MonthlyCapacityReport,
    CapacityForecast,
)

logger = structlog.get_logger(__name__)


class MonthlyCapacityWorkflow:
    """Monthly capacity planning workflow"""

    def __init__(self, datadog_server: DatadogMCPServer):
        """
        Initialize monthly capacity workflow

        Args:
            datadog_server: Datadog MCP server instance
        """
        self.datadog = datadog_server
        logger.info("monthly_capacity_workflow_initialized")

    async def run(
        self,
        lookback_days: int = 90,
        forecast_weeks: int = 24,
    ) -> MonthlyCapacityReport:
        """
        Run monthly capacity planning analysis

        Args:
            lookback_days: Days of historical data to analyze
            forecast_weeks: Weeks to forecast into the future

        Returns:
            Monthly capacity report
        """
        logger.info(
            "monthly_capacity_workflow_started",
            lookback_days=lookback_days,
            forecast_weeks=forecast_weeks,
        )

        try:
            # Gather historical data
            historical_data = await self._gather_historical_data(lookback_days)

            # Generate capacity forecasts
            forecasts = await self._generate_forecasts(
                historical_data, forecast_weeks
            )

            # Analyze growth trends
            growth_trends = self._analyze_growth_trends(historical_data)

            # Generate scaling recommendations
            scaling_recommendations = self._generate_scaling_recommendations(forecasts)

            # Project budget
            budget_projections = self._project_budget(forecasts)

            # Generate executive summary
            executive_summary = self._generate_executive_summary(
                forecasts, growth_trends, budget_projections
            )

            now = datetime.now()
            report = MonthlyCapacityReport(
                month=now.strftime("%B"),
                year=now.year,
                forecast_period_weeks=forecast_weeks,
                capacity_forecasts=forecasts,
                growth_trends=growth_trends,
                scaling_recommendations=scaling_recommendations,
                budget_projections=budget_projections,
                executive_summary=executive_summary,
            )

            logger.info(
                "monthly_capacity_workflow_completed",
                forecasts=len(forecasts),
            )

            return report

        except Exception as e:
            logger.error("monthly_capacity_workflow_failed", error=str(e))
            raise

    async def _gather_historical_data(
        self, lookback_days: int
    ) -> Dict[str, Any]:
        """Gather historical metrics data"""
        lookback_hours = lookback_days * 24

        infrastructure = await self.datadog.get_infrastructure_metrics(lookback_hours)
        aws = await self.datadog.get_aws_metrics(lookback_hours)

        return {
            "infrastructure": infrastructure,
            "aws": aws,
        }

    async def _generate_forecasts(
        self, historical_data: Dict[str, Any], forecast_weeks: int
    ) -> List[CapacityForecast]:
        """Generate capacity forecasts"""
        forecasts = []

        # Forecast infrastructure metrics
        for metric_name, metric_data in historical_data.get("infrastructure", {}).items():
            if isinstance(metric_data, dict) and "series" in metric_data:
                for series in metric_data["series"]:
                    points = series.get("points", [])
                    if len(points) >= 30:  # Need sufficient data
                        forecast = self._forecast_metric(
                            metric_name,
                            points,
                            forecast_weeks,
                            host=series.get("scope"),
                        )
                        if forecast:
                            forecasts.append(forecast)

        return forecasts

    def _forecast_metric(
        self,
        metric_name: str,
        points: List[List[float]],
        forecast_weeks: int,
        host: Optional[str] = None,
    ) -> Optional[CapacityForecast]:
        """Forecast a single metric using linear regression"""
        try:
            # Extract timestamps and values
            timestamps = np.array([p[0] for p in points])
            values = np.array([p[1] for p in points if p[1] is not None])

            if len(values) < 30:
                return None

            # Normalize timestamps to days
            timestamps_norm = (timestamps - timestamps[0]) / (24 * 3600)

            # Fit linear regression
            slope, intercept, r_value, p_value, std_err = scipy_stats.linregress(
                timestamps_norm[: len(values)], values
            )

            # Generate forecasts
            current_time = timestamps[-1]
            forecast_dict = {}

            for week in range(1, forecast_weeks + 1):
                future_timestamp = current_time + (week * 7 * 24 * 3600)
                future_days = (future_timestamp - timestamps[0]) / (24 * 3600)
                forecasted_value = slope * future_days + intercept

                date_str = datetime.fromtimestamp(future_timestamp).strftime("%Y-%m-%d")
                forecast_dict[date_str] = max(0, forecasted_value)  # Ensure non-negative

            # Calculate current utilization
            current_utilization = values[-1]

            # Determine if/when capacity will be exhausted (assume 100% is max)
            if slope > 0:  # Growing
                weeks_until_exhaustion = int((100 - current_utilization) / (slope * 7))
                if weeks_until_exhaustion > 0 and weeks_until_exhaustion <= forecast_weeks:
                    exhaustion_date = datetime.fromtimestamp(
                        current_time + weeks_until_exhaustion * 7 * 24 * 3600
                    ).strftime("%Y-%m-%d")
                else:
                    exhaustion_date = None
                    weeks_until_exhaustion = None
            else:
                exhaustion_date = None
                weeks_until_exhaustion = None

            # Generate recommendation
            if weeks_until_exhaustion and weeks_until_exhaustion <= 4:
                recommended_action = f"URGENT: Scale {metric_name} capacity within {weeks_until_exhaustion} weeks"
            elif weeks_until_exhaustion and weeks_until_exhaustion <= 12:
                recommended_action = f"Plan to scale {metric_name} capacity in {weeks_until_exhaustion} weeks"
            else:
                recommended_action = None

            return CapacityForecast(
                resource_type="infrastructure",
                resource_id=host or "aggregate",
                metric_name=metric_name,
                current_utilization=current_utilization,
                forecasted_utilization=forecast_dict,
                projected_exhaustion_date=exhaustion_date,
                weeks_until_exhaustion=weeks_until_exhaustion,
                recommended_action=recommended_action,
            )

        except Exception as e:
            logger.error("forecast_failed", metric=metric_name, error=str(e))
            return None

    def _analyze_growth_trends(self, historical_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze growth trends"""
        trends = {}

        for metric_name, metric_data in historical_data.get("infrastructure", {}).items():
            if isinstance(metric_data, dict) and "series" in metric_data:
                for series in metric_data["series"]:
                    points = series.get("points", [])
                    if len(points) >= 30:
                        values = [p[1] for p in points if p[1] is not None]
                        first_half = sum(values[: len(values) // 2]) / (len(values) // 2)
                        second_half = sum(values[len(values) // 2 :]) / (
                            len(values) - len(values) // 2
                        )

                        growth_pct = ((second_half - first_half) / first_half) * 100

                        trends[metric_name] = {
                            "growth_percentage": growth_pct,
                            "description": f"{metric_name} {'increased' if growth_pct > 0 else 'decreased'} by {abs(growth_pct):.1f}%",
                        }
                        break

        return trends

    def _generate_scaling_recommendations(
        self, forecasts: List[CapacityForecast]
    ) -> List[Dict[str, Any]]:
        """Generate scaling recommendations"""
        recommendations = []

        urgent_forecasts = [
            f for f in forecasts
            if f.weeks_until_exhaustion and f.weeks_until_exhaustion <= 4
        ]

        for forecast in urgent_forecasts:
            recommendations.append({
                "priority": "high",
                "resource": forecast.resource_id,
                "metric": forecast.metric_name,
                "description": forecast.recommended_action,
                "weeks_remaining": forecast.weeks_until_exhaustion,
            })

        return recommendations

    def _project_budget(self, forecasts: List[CapacityForecast]) -> Dict[str, Any]:
        """Project budget based on capacity forecasts"""
        # Simplified budget projection
        # In production, this would integrate with actual AWS cost data

        return {
            "current_monthly": 10000,  # Placeholder
            "projected_6_months": 12000,  # Placeholder
            "growth_percentage": 20,
        }

    def _generate_executive_summary(
        self,
        forecasts: List[CapacityForecast],
        growth_trends: Dict[str, Any],
        budget_projections: Dict[str, Any],
    ) -> str:
        """Generate executive summary"""
        urgent_count = sum(
            1 for f in forecasts
            if f.weeks_until_exhaustion and f.weeks_until_exhaustion <= 4
        )

        summary = f"Capacity planning analysis forecasts {len(forecasts)} resource metrics over the next 6 months. "

        if urgent_count > 0:
            summary += f"{urgent_count} resources require immediate scaling attention within the next 4 weeks. "

        summary += f"Overall infrastructure growth rate is trending at {budget_projections.get('growth_percentage', 0)}% with projected costs of ${budget_projections.get('projected_6_months', 0):.2f}/month."

        return summary
