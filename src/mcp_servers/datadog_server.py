"""
Datadog MCP Server
Provides tools for querying Datadog metrics and monitoring data.
"""

import os
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import asyncio

from datadog_api_client import ApiClient, Configuration
from datadog_api_client.v1.api.metrics_api import MetricsApi
from datadog_api_client.v2.api.metrics_api import MetricsApi as MetricsApiV2
from datadog_api_client.v1.model.metrics_query_response import MetricsQueryResponse
import structlog

logger = structlog.get_logger(__name__)


class DatadogMCPServer:
    """MCP Server for Datadog integration"""

    def __init__(
        self,
        api_key: Optional[str] = None,
        app_key: Optional[str] = None,
        site: Optional[str] = None,
    ):
        """
        Initialize Datadog MCP Server

        Args:
            api_key: Datadog API key
            app_key: Datadog application key
            site: Datadog site (e.g., datadoghq.com)
        """
        self.api_key = api_key or os.getenv("DATADOG_API_KEY")
        self.app_key = app_key or os.getenv("DATADOG_APP_KEY")
        self.site = site or os.getenv("DATADOG_SITE", "datadoghq.com")

        if not self.api_key or not self.app_key:
            raise ValueError("Datadog API key and App key are required")

        # Configure Datadog client
        self.configuration = Configuration()
        self.configuration.api_key["apiKeyAuth"] = self.api_key
        self.configuration.api_key["appKeyAuth"] = self.app_key
        self.configuration.server_variables["site"] = self.site

        logger.info("datadog_mcp_server_initialized", site=self.site)

    async def query_metrics(
        self,
        query: str,
        start_time: Optional[int] = None,
        end_time: Optional[int] = None,
        lookback_hours: int = 24,
    ) -> Dict[str, Any]:
        """
        Query Datadog metrics

        Args:
            query: Datadog metric query (e.g., "avg:system.cpu.user{*} by {host}")
            start_time: Start timestamp (epoch seconds)
            end_time: End timestamp (epoch seconds)
            lookback_hours: Hours to look back if start/end not provided

        Returns:
            Dictionary containing metric data
        """
        try:
            if not start_time or not end_time:
                end_time = int(datetime.now().timestamp())
                start_time = int((datetime.now() - timedelta(hours=lookback_hours)).timestamp())

            with ApiClient(self.configuration) as api_client:
                api_instance = MetricsApi(api_client)
                response = api_instance.query_metrics(
                    _from=start_time,
                    to=end_time,
                    query=query,
                )

                result = {
                    "query": query,
                    "start_time": start_time,
                    "end_time": end_time,
                    "series": [],
                }

                if response.series:
                    for series in response.series:
                        result["series"].append({
                            "metric": series.get("expression"),
                            "scope": series.get("scope"),
                            "tag_set": series.get("tag_set", []),
                            "points": series.get("pointlist", []),
                            "length": len(series.get("pointlist", [])),
                        })

                logger.info(
                    "datadog_metrics_queried",
                    query=query,
                    series_count=len(result["series"]),
                )
                return result

        except Exception as e:
            logger.error("datadog_query_error", query=query, error=str(e))
            raise

    async def get_infrastructure_metrics(
        self,
        lookback_hours: int = 24,
    ) -> Dict[str, Any]:
        """
        Get core infrastructure metrics (CPU, Memory, Disk, Network)

        Args:
            lookback_hours: Hours of historical data to retrieve

        Returns:
            Dictionary containing all infrastructure metrics
        """
        queries = {
            "cpu_utilization": "avg:system.cpu.user{*} by {host}",
            "memory_used": "avg:system.mem.used{*} by {host}",
            "memory_available": "avg:system.mem.usable{*} by {host}",
            "disk_used": "avg:system.disk.used{*} by {host,device}",
            "disk_io_util": "avg:system.io.util{*} by {host,device}",
            "network_bytes_sent": "sum:system.net.bytes_sent{*} by {host}",
            "network_bytes_rcvd": "sum:system.net.bytes_rcvd{*} by {host}",
        }

        results = {}
        tasks = []

        for metric_name, query in queries.items():
            tasks.append(self._query_with_name(metric_name, query, lookback_hours))

        responses = await asyncio.gather(*tasks, return_exceptions=True)

        for metric_name, response in zip(queries.keys(), responses):
            if isinstance(response, Exception):
                logger.error("metric_query_failed", metric=metric_name, error=str(response))
                results[metric_name] = {"error": str(response)}
            else:
                results[metric_name] = response

        return results

    async def get_application_metrics(
        self,
        service_name: Optional[str] = None,
        lookback_hours: int = 24,
    ) -> Dict[str, Any]:
        """
        Get application performance metrics (latency, request rate, errors)

        Args:
            service_name: Service to filter by (optional)
            lookback_hours: Hours of historical data to retrieve

        Returns:
            Dictionary containing application metrics
        """
        service_filter = f"{{service:{service_name}}}" if service_name else "{*}"

        queries = {
            "latency_p50": f"avg:trace.http.request.duration{service_filter} by {{service}}.p50",
            "latency_p95": f"avg:trace.http.request.duration{service_filter} by {{service}}.p95",
            "latency_p99": f"avg:trace.http.request.duration{service_filter} by {{service}}.p99",
            "request_rate": f"sum:trace.http.request.hits{service_filter} by {{service}}.as_rate()",
            "error_rate": f"sum:trace.http.request.errors{service_filter} by {{service}}.as_rate()",
            "apdex_score": f"avg:trace.http.request.apdex{service_filter} by {{service}}",
        }

        results = {}
        tasks = []

        for metric_name, query in queries.items():
            tasks.append(self._query_with_name(metric_name, query, lookback_hours))

        responses = await asyncio.gather(*tasks, return_exceptions=True)

        for metric_name, response in zip(queries.keys(), responses):
            if isinstance(response, Exception):
                logger.error("metric_query_failed", metric=metric_name, error=str(response))
                results[metric_name] = {"error": str(response)}
            else:
                results[metric_name] = response

        return results

    async def get_aws_metrics(
        self,
        lookback_hours: int = 24,
    ) -> Dict[str, Any]:
        """
        Get AWS resource metrics from Datadog

        Args:
            lookback_hours: Hours of historical data to retrieve

        Returns:
            Dictionary containing AWS metrics
        """
        queries = {
            "ec2_cpu_credits": "avg:aws.ec2.cpucredit_balance{*} by {instance_id}",
            "rds_connections": "avg:aws.rds.database_connections{*} by {dbinstanceidentifier}",
            "rds_free_storage": "avg:aws.rds.free_storage_space{*} by {dbinstanceidentifier}",
            "elb_request_count": "sum:aws.elb.request_count{*} by {loadbalancer}",
            "lambda_invocations": "sum:aws.lambda.invocations{*} by {functionname}",
            "lambda_duration": "avg:aws.lambda.duration{*} by {functionname}",
            "lambda_errors": "sum:aws.lambda.errors{*} by {functionname}",
        }

        results = {}
        tasks = []

        for metric_name, query in queries.items():
            tasks.append(self._query_with_name(metric_name, query, lookback_hours))

        responses = await asyncio.gather(*tasks, return_exceptions=True)

        for metric_name, response in zip(queries.keys(), responses):
            if isinstance(response, Exception):
                logger.error("metric_query_failed", metric=metric_name, error=str(response))
                results[metric_name] = {"error": str(response)}
            else:
                results[metric_name] = response

        return results

    async def _query_with_name(
        self,
        metric_name: str,
        query: str,
        lookback_hours: int,
    ) -> Dict[str, Any]:
        """Helper method to query and attach metric name"""
        result = await self.query_metrics(query, lookback_hours=lookback_hours)
        result["metric_name"] = metric_name
        return result

    def calculate_statistics(self, points: List[List[float]]) -> Dict[str, float]:
        """
        Calculate statistics for a list of metric points

        Args:
            points: List of [timestamp, value] pairs

        Returns:
            Dictionary with min, max, avg, current values
        """
        if not points:
            return {"min": 0, "max": 0, "avg": 0, "current": 0, "count": 0}

        values = [p[1] for p in points if p[1] is not None]

        if not values:
            return {"min": 0, "max": 0, "avg": 0, "current": 0, "count": 0}

        return {
            "min": min(values),
            "max": max(values),
            "avg": sum(values) / len(values),
            "current": values[-1],
            "count": len(values),
        }
