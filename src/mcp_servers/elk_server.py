"""
ELK MCP Server
Provides tools for querying Elasticsearch logs and performing log analysis.
"""

import os
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import asyncio

from elasticsearch import AsyncElasticsearch
from elasticsearch.helpers import async_scan
import structlog

logger = structlog.get_logger(__name__)


class ELKMCPServer:
    """MCP Server for ELK Stack integration"""

    def __init__(
        self,
        elasticsearch_url: Optional[str] = None,
        username: Optional[str] = None,
        password: Optional[str] = None,
    ):
        """
        Initialize ELK MCP Server

        Args:
            elasticsearch_url: Elasticsearch URL
            username: Elasticsearch username
            password: Elasticsearch password
        """
        self.elasticsearch_url = elasticsearch_url or os.getenv(
            "ELASTICSEARCH_URL", "http://localhost:9200"
        )
        self.username = username or os.getenv("ELASTICSEARCH_USERNAME")
        self.password = password or os.getenv("ELASTICSEARCH_PASSWORD")

        # Initialize Elasticsearch client
        es_config = {"hosts": [self.elasticsearch_url]}

        if self.username and self.password:
            es_config["basic_auth"] = (self.username, self.password)

        self.es_client = AsyncElasticsearch(**es_config)

        logger.info("elk_mcp_server_initialized", url=self.elasticsearch_url)

    async def close(self):
        """Close Elasticsearch connection"""
        await self.es_client.close()

    async def search_error_logs(
        self,
        lookback_hours: int = 24,
        service_name: Optional[str] = None,
        index_pattern: str = "logs-*",
    ) -> Dict[str, Any]:
        """
        Search for error logs

        Args:
            lookback_hours: Hours to look back
            service_name: Filter by service name
            index_pattern: Elasticsearch index pattern

        Returns:
            Error log analysis results
        """
        try:
            query = {
                "bool": {
                    "must": [
                        {
                            "range": {
                                "@timestamp": {
                                    "gte": f"now-{lookback_hours}h",
                                    "lte": "now",
                                }
                            }
                        },
                        {
                            "terms": {
                                "log.level": ["ERROR", "FATAL", "CRITICAL"]
                            }
                        },
                    ]
                }
            }

            if service_name:
                query["bool"]["must"].append({
                    "term": {"service.name.keyword": service_name}
                })

            search_body = {
                "query": query,
                "size": 0,
                "aggs": {
                    "errors_by_service": {
                        "terms": {
                            "field": "service.name.keyword",
                            "size": 50,
                        }
                    },
                    "errors_over_time": {
                        "date_histogram": {
                            "field": "@timestamp",
                            "fixed_interval": "1h",
                        }
                    },
                    "error_levels": {
                        "terms": {
                            "field": "log.level",
                            "size": 10,
                        }
                    },
                },
            }

            response = await self.es_client.search(
                index=index_pattern,
                body=search_body,
            )

            result = {
                "total_errors": response["hits"]["total"]["value"],
                "errors_by_service": [
                    {"service": b["key"], "count": b["doc_count"]}
                    for b in response["aggregations"]["errors_by_service"]["buckets"]
                ],
                "errors_over_time": [
                    {
                        "timestamp": b["key_as_string"],
                        "count": b["doc_count"],
                    }
                    for b in response["aggregations"]["errors_over_time"]["buckets"]
                ],
                "error_levels": [
                    {"level": b["key"], "count": b["doc_count"]}
                    for b in response["aggregations"]["error_levels"]["buckets"]
                ],
            }

            logger.info(
                "error_logs_searched",
                total_errors=result["total_errors"],
                services=len(result["errors_by_service"]),
            )

            return result

        except Exception as e:
            logger.error("error_log_search_failed", error=str(e))
            raise

    async def search_exceptions(
        self,
        lookback_hours: int = 24,
        service_name: Optional[str] = None,
        index_pattern: str = "logs-*",
        max_unique_exceptions: int = 100,
    ) -> Dict[str, Any]:
        """
        Search for application exceptions

        Args:
            lookback_hours: Hours to look back
            service_name: Filter by service name
            index_pattern: Elasticsearch index pattern
            max_unique_exceptions: Maximum unique exception messages to return

        Returns:
            Exception analysis results
        """
        try:
            query = {
                "bool": {
                    "must": [
                        {
                            "range": {
                                "@timestamp": {
                                    "gte": f"now-{lookback_hours}h",
                                    "lte": "now",
                                }
                            }
                        },
                        {
                            "exists": {
                                "field": "error.stack_trace"
                            }
                        },
                    ]
                }
            }

            if service_name:
                query["bool"]["must"].append({
                    "term": {"service.name.keyword": service_name}
                })

            search_body = {
                "query": query,
                "size": 0,
                "aggs": {
                    "exception_types": {
                        "terms": {
                            "field": "error.type.keyword",
                            "size": 20,
                        }
                    },
                    "exception_messages": {
                        "terms": {
                            "field": "error.message.keyword",
                            "size": max_unique_exceptions,
                        }
                    },
                    "exceptions_by_service": {
                        "terms": {
                            "field": "service.name.keyword",
                            "size": 50,
                        }
                    },
                },
            }

            response = await self.es_client.search(
                index=index_pattern,
                body=search_body,
            )

            result = {
                "total_exceptions": response["hits"]["total"]["value"],
                "exception_types": [
                    {"type": b["key"], "count": b["doc_count"]}
                    for b in response["aggregations"]["exception_types"]["buckets"]
                ],
                "top_exception_messages": [
                    {"message": b["key"], "count": b["doc_count"]}
                    for b in response["aggregations"]["exception_messages"]["buckets"]
                ],
                "exceptions_by_service": [
                    {"service": b["key"], "count": b["doc_count"]}
                    for b in response["aggregations"]["exceptions_by_service"]["buckets"]
                ],
            }

            logger.info(
                "exceptions_searched",
                total_exceptions=result["total_exceptions"],
                unique_types=len(result["exception_types"]),
            )

            return result

        except Exception as e:
            logger.error("exception_search_failed", error=str(e))
            raise

    async def search_performance_issues(
        self,
        lookback_hours: int = 24,
        slow_request_threshold_ms: int = 1000,
        index_pattern: str = "logs-*",
    ) -> Dict[str, Any]:
        """
        Search for performance degradation indicators (slow requests, 5xx errors)

        Args:
            lookback_hours: Hours to look back
            slow_request_threshold_ms: Threshold for slow requests in milliseconds
            index_pattern: Elasticsearch index pattern

        Returns:
            Performance issue analysis results
        """
        try:
            query = {
                "bool": {
                    "must": [
                        {
                            "range": {
                                "@timestamp": {
                                    "gte": f"now-{lookback_hours}h",
                                    "lte": "now",
                                }
                            }
                        },
                    ],
                    "should": [
                        {
                            "range": {
                                "http.response.status_code": {
                                    "gte": 500
                                }
                            }
                        },
                        {
                            "range": {
                                "http.response.duration": {
                                    "gte": slow_request_threshold_ms
                                }
                            }
                        },
                    ],
                    "minimum_should_match": 1,
                }
            }

            search_body = {
                "query": query,
                "size": 0,
                "aggs": {
                    "slow_endpoints": {
                        "terms": {
                            "field": "http.request.path.keyword",
                            "size": 50,
                            "order": {
                                "avg_duration": "desc"
                            },
                        },
                        "aggs": {
                            "avg_duration": {
                                "avg": {
                                    "field": "http.response.duration"
                                }
                            },
                            "max_duration": {
                                "max": {
                                    "field": "http.response.duration"
                                }
                            },
                        },
                    },
                    "status_5xx_by_endpoint": {
                        "filter": {
                            "range": {
                                "http.response.status_code": {
                                    "gte": 500
                                }
                            }
                        },
                        "aggs": {
                            "endpoints": {
                                "terms": {
                                    "field": "http.request.path.keyword",
                                    "size": 50,
                                }
                            }
                        },
                    },
                    "performance_over_time": {
                        "date_histogram": {
                            "field": "@timestamp",
                            "fixed_interval": "1h",
                        },
                        "aggs": {
                            "avg_duration": {
                                "avg": {
                                    "field": "http.response.duration"
                                }
                            },
                        },
                    },
                },
            }

            response = await self.es_client.search(
                index=index_pattern,
                body=search_body,
            )

            result = {
                "total_performance_issues": response["hits"]["total"]["value"],
                "slow_endpoints": [
                    {
                        "endpoint": b["key"],
                        "count": b["doc_count"],
                        "avg_duration_ms": round(b["avg_duration"]["value"], 2),
                        "max_duration_ms": round(b["max_duration"]["value"], 2),
                    }
                    for b in response["aggregations"]["slow_endpoints"]["buckets"]
                ],
                "status_5xx_endpoints": [
                    {"endpoint": b["key"], "count": b["doc_count"]}
                    for b in response["aggregations"]["status_5xx_by_endpoint"]["endpoints"]["buckets"]
                ],
                "performance_trend": [
                    {
                        "timestamp": b["key_as_string"],
                        "avg_duration_ms": round(b["avg_duration"]["value"], 2) if b["avg_duration"]["value"] else 0,
                        "request_count": b["doc_count"],
                    }
                    for b in response["aggregations"]["performance_over_time"]["buckets"]
                ],
            }

            logger.info(
                "performance_issues_searched",
                total_issues=result["total_performance_issues"],
                slow_endpoints=len(result["slow_endpoints"]),
            )

            return result

        except Exception as e:
            logger.error("performance_issue_search_failed", error=str(e))
            raise

    async def custom_query(
        self,
        query_body: Dict[str, Any],
        index_pattern: str = "logs-*",
    ) -> Dict[str, Any]:
        """
        Execute a custom Elasticsearch query

        Args:
            query_body: Elasticsearch query DSL
            index_pattern: Elasticsearch index pattern

        Returns:
            Query results
        """
        try:
            response = await self.es_client.search(
                index=index_pattern,
                body=query_body,
            )

            logger.info("custom_query_executed", hits=response["hits"]["total"]["value"])

            return response

        except Exception as e:
            logger.error("custom_query_failed", error=str(e))
            raise
