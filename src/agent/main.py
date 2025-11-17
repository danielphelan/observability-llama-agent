"""
Observability Insights Agent - Main Entry Point
"""

import os
import sys
import argparse
import asyncio
from pathlib import Path

import structlog
from dotenv import load_dotenv

from ..mcp_servers import DatadogMCPServer, ELKMCPServer, GitHubMCPServer
from ..workflows import (
    DailyHealthWorkflow,
    WeeklyReportingWorkflow,
    MonthlyCapacityWorkflow,
)
from ..utils.anomaly_detector import AnomalyDetector
from ..utils.report_generator import ReportGenerator
from ..utils.cost_optimizer import CostOptimizer

# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


class ObservabilityInsightsAgent:
    """Main agent class"""

    def __init__(self):
        """Initialize the agent"""
        # Load environment variables
        load_dotenv()

        # Initialize MCP servers
        self.datadog = DatadogMCPServer()
        self.elk = ELKMCPServer()
        self.github = GitHubMCPServer()

        # Initialize utilities
        self.anomaly_detector = AnomalyDetector()
        self.report_generator = ReportGenerator()
        self.cost_optimizer = CostOptimizer()

        # Initialize workflows
        self.daily_workflow = DailyHealthWorkflow(
            self.datadog,
            self.elk,
            self.github,
            self.anomaly_detector,
        )
        self.weekly_workflow = WeeklyReportingWorkflow()
        self.monthly_workflow = MonthlyCapacityWorkflow(self.datadog)

        logger.info("observability_insights_agent_initialized")

    async def run_daily_analysis(
        self,
        lookback_hours: int = 24,
        repos: list = None,
        output_format: str = "markdown",
    ):
        """
        Run daily health analysis

        Args:
            lookback_hours: Hours to analyze
            repos: GitHub repositories to check
            output_format: Report format (markdown, html, json)
        """
        logger.info("starting_daily_analysis", lookback_hours=lookback_hours)

        try:
            # Run workflow
            report = await self.daily_workflow.run(
                lookback_hours=lookback_hours,
                github_repos=repos or [],
            )

            # Generate report
            report_path = self.report_generator.generate_daily_report(
                report, format=output_format
            )

            logger.info("daily_analysis_completed", report_path=report_path)
            print(f"Daily health report generated: {report_path}")

            return report

        except Exception as e:
            logger.error("daily_analysis_failed", error=str(e))
            raise

    async def run_weekly_report(self, output_format: str = "markdown"):
        """
        Generate weekly summary report

        Args:
            output_format: Report format (markdown, html, json)
        """
        logger.info("starting_weekly_report")

        try:
            # Run workflow
            report = await self.weekly_workflow.run()

            # Generate report
            report_path = self.report_generator.generate_weekly_report(
                report, format=output_format
            )

            logger.info("weekly_report_completed", report_path=report_path)
            print(f"Weekly report generated: {report_path}")

            return report

        except Exception as e:
            logger.error("weekly_report_failed", error=str(e))
            raise

    async def run_monthly_capacity_planning(
        self,
        lookback_days: int = 90,
        forecast_weeks: int = 24,
        output_format: str = "markdown",
    ):
        """
        Run monthly capacity planning analysis

        Args:
            lookback_days: Days of historical data to analyze
            forecast_weeks: Weeks to forecast
            output_format: Report format (markdown, html, json)
        """
        logger.info("starting_monthly_capacity_planning")

        try:
            # Run workflow
            report = await self.monthly_workflow.run(
                lookback_days=lookback_days,
                forecast_weeks=forecast_weeks,
            )

            # Generate report
            report_path = self.report_generator.generate_monthly_report(
                report, format=output_format
            )

            logger.info("monthly_capacity_planning_completed", report_path=report_path)
            print(f"Monthly capacity report generated: {report_path}")

            return report

        except Exception as e:
            logger.error("monthly_capacity_planning_failed", error=str(e))
            raise

    async def run_cost_analysis(self):
        """Run cost optimization analysis"""
        logger.info("starting_cost_analysis")

        try:
            # Analyze EC2 instances
            ec2_recommendations = await self.cost_optimizer.analyze_ec2_instances()

            # Analyze RDS instances
            rds_recommendations = await self.cost_optimizer.analyze_rds_instances()

            # Analyze EBS volumes
            ebs_recommendations = await self.cost_optimizer.analyze_ebs_volumes()

            # Get cost breakdown
            cost_breakdown = await self.cost_optimizer.get_cost_by_service()

            all_recommendations = (
                ec2_recommendations + rds_recommendations + ebs_recommendations
            )

            total_savings = sum(r.potential_savings for r in all_recommendations)

            logger.info(
                "cost_analysis_completed",
                recommendations=len(all_recommendations),
                potential_savings=total_savings,
            )

            print(f"\nCost Optimization Analysis:")
            print(f"  Total Recommendations: {len(all_recommendations)}")
            print(f"  Potential Monthly Savings: ${total_savings:.2f}")
            print(f"\nTop Recommendations:")

            for rec in sorted(
                all_recommendations, key=lambda x: x.potential_savings, reverse=True
            )[:5]:
                print(
                    f"  - [{rec.priority.upper()}] {rec.resource_type}:{rec.resource_id} - ${rec.potential_savings:.2f}/month"
                )
                print(f"    {rec.description}")
                print(f"    Action: {rec.action_required}\n")

            return {
                "recommendations": all_recommendations,
                "cost_breakdown": cost_breakdown,
                "total_potential_savings": total_savings,
            }

        except Exception as e:
            logger.error("cost_analysis_failed", error=str(e))
            raise

    async def cleanup(self):
        """Cleanup resources"""
        await self.elk.close()
        logger.info("agent_cleanup_completed")


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Observability Insights Agent - AI-powered observability analysis"
    )

    parser.add_argument(
        "command",
        choices=["daily", "weekly", "monthly", "cost"],
        help="Analysis type to run",
    )

    parser.add_argument(
        "--lookback-hours",
        type=int,
        default=24,
        help="Hours to look back for daily analysis (default: 24)",
    )

    parser.add_argument(
        "--lookback-days",
        type=int,
        default=90,
        help="Days to look back for monthly analysis (default: 90)",
    )

    parser.add_argument(
        "--forecast-weeks",
        type=int,
        default=24,
        help="Weeks to forecast for capacity planning (default: 24)",
    )

    parser.add_argument(
        "--repos",
        nargs="+",
        help="GitHub repositories to monitor (e.g., org/repo1 org/repo2)",
    )

    parser.add_argument(
        "--format",
        choices=["markdown", "html", "json"],
        default="markdown",
        help="Output format for reports (default: markdown)",
    )

    args = parser.parse_args()

    # Create and run agent
    agent = ObservabilityInsightsAgent()

    try:
        if args.command == "daily":
            asyncio.run(
                agent.run_daily_analysis(
                    lookback_hours=args.lookback_hours,
                    repos=args.repos,
                    output_format=args.format,
                )
            )
        elif args.command == "weekly":
            asyncio.run(agent.run_weekly_report(output_format=args.format))
        elif args.command == "monthly":
            asyncio.run(
                agent.run_monthly_capacity_planning(
                    lookback_days=args.lookback_days,
                    forecast_weeks=args.forecast_weeks,
                    output_format=args.format,
                )
            )
        elif args.command == "cost":
            asyncio.run(agent.run_cost_analysis())

    except KeyboardInterrupt:
        logger.info("agent_interrupted_by_user")
        print("\nAgent interrupted by user")
    except Exception as e:
        logger.error("agent_execution_failed", error=str(e))
        print(f"\nError: {e}")
        sys.exit(1)
    finally:
        asyncio.run(agent.cleanup())


if __name__ == "__main__":
    main()
