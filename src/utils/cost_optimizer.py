"""
AWS Cost Optimization Analyzer
Identifies cost savings opportunities in AWS infrastructure.
"""

import os
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass

import boto3
from botocore.exceptions import ClientError
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class CostRecommendation:
    """Represents a cost optimization recommendation"""
    resource_type: str
    resource_id: str
    recommendation_type: str
    current_cost: float
    potential_savings: float
    description: str
    priority: str  # "high", "medium", "low"
    action_required: str


class CostOptimizer:
    """AWS Cost Optimization Analyzer"""

    def __init__(
        self,
        region: Optional[str] = None,
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None,
    ):
        """
        Initialize Cost Optimizer

        Args:
            region: AWS region
            access_key: AWS access key ID
            secret_key: AWS secret access key
        """
        self.region = region or os.getenv("AWS_REGION", "us-east-1")

        session_kwargs = {"region_name": self.region}

        if access_key and secret_key:
            session_kwargs["aws_access_key_id"] = access_key
            session_kwargs["aws_secret_access_key"] = secret_key

        self.session = boto3.Session(**session_kwargs)
        self.ec2_client = self.session.client("ec2")
        self.rds_client = self.session.client("rds")
        self.ce_client = self.session.client("ce")  # Cost Explorer
        self.cloudwatch_client = self.session.client("cloudwatch")

        logger.info("cost_optimizer_initialized", region=self.region)

    async def analyze_ec2_instances(
        self,
        utilization_threshold: float = 10.0,
        lookback_days: int = 7,
    ) -> List[CostRecommendation]:
        """
        Analyze EC2 instances for optimization opportunities

        Args:
            utilization_threshold: CPU utilization threshold (%)
            lookback_days: Days to analyze

        Returns:
            List of cost recommendations
        """
        recommendations = []

        try:
            # Get all running EC2 instances
            response = self.ec2_client.describe_instances(
                Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
            )

            for reservation in response["Reservations"]:
                for instance in reservation["Instances"]:
                    instance_id = instance["InstanceId"]
                    instance_type = instance["InstanceType"]

                    # Get CPU utilization
                    cpu_stats = await self._get_ec2_cpu_utilization(
                        instance_id, lookback_days
                    )

                    avg_cpu = cpu_stats.get("average", 0)

                    # Check for underutilization
                    if avg_cpu < utilization_threshold:
                        # Estimate cost savings
                        estimated_savings = await self._estimate_instance_cost(
                            instance_type
                        )

                        recommendations.append(CostRecommendation(
                            resource_type="EC2",
                            resource_id=instance_id,
                            recommendation_type="underutilized",
                            current_cost=estimated_savings,
                            potential_savings=estimated_savings * 0.5,  # Conservative estimate
                            description=f"Instance {instance_id} ({instance_type}) has low CPU "
                                        f"utilization ({avg_cpu:.2f}% avg over {lookback_days} days)",
                            priority="medium" if avg_cpu < 5 else "low",
                            action_required="Consider downsizing instance type or terminating if unused",
                        ))

            logger.info(
                "ec2_analysis_complete",
                recommendations=len(recommendations),
            )

        except ClientError as e:
            logger.error("ec2_analysis_failed", error=str(e))

        return recommendations

    async def analyze_rds_instances(
        self,
        utilization_threshold: float = 20.0,
        lookback_days: int = 7,
    ) -> List[CostRecommendation]:
        """
        Analyze RDS instances for optimization opportunities

        Args:
            utilization_threshold: CPU utilization threshold (%)
            lookback_days: Days to analyze

        Returns:
            List of cost recommendations
        """
        recommendations = []

        try:
            response = self.rds_client.describe_db_instances()

            for db_instance in response["DBInstances"]:
                db_id = db_instance["DBInstanceIdentifier"]
                instance_class = db_instance["DBInstanceClass"]

                # Get CPU utilization
                cpu_stats = await self._get_rds_cpu_utilization(db_id, lookback_days)
                avg_cpu = cpu_stats.get("average", 0)

                # Check for underutilization
                if avg_cpu < utilization_threshold:
                    estimated_cost = await self._estimate_rds_cost(instance_class)

                    recommendations.append(CostRecommendation(
                        resource_type="RDS",
                        resource_id=db_id,
                        recommendation_type="underutilized",
                        current_cost=estimated_cost,
                        potential_savings=estimated_cost * 0.4,
                        description=f"RDS instance {db_id} ({instance_class}) has low CPU "
                                    f"utilization ({avg_cpu:.2f}% avg)",
                        priority="medium",
                        action_required="Consider downsizing instance class",
                    ))

                # Check storage utilization
                allocated_storage = db_instance["AllocatedStorage"]
                storage_stats = await self._get_rds_storage_utilization(
                    db_id, lookback_days
                )
                free_storage_pct = storage_stats.get("free_percentage", 100)

                if free_storage_pct > 50:
                    storage_cost = allocated_storage * 0.115  # Rough estimate per GB/month
                    potential_savings = storage_cost * (free_storage_pct / 100) * 0.5

                    recommendations.append(CostRecommendation(
                        resource_type="RDS",
                        resource_id=db_id,
                        recommendation_type="oversized_storage",
                        current_cost=storage_cost,
                        potential_savings=potential_savings,
                        description=f"RDS instance {db_id} has {free_storage_pct:.1f}% "
                                    f"free storage",
                        priority="low",
                        action_required="Consider reducing allocated storage",
                    ))

            logger.info("rds_analysis_complete", recommendations=len(recommendations))

        except ClientError as e:
            logger.error("rds_analysis_failed", error=str(e))

        return recommendations

    async def analyze_ebs_volumes(self) -> List[CostRecommendation]:
        """
        Analyze EBS volumes for optimization opportunities

        Returns:
            List of cost recommendations
        """
        recommendations = []

        try:
            response = self.ec2_client.describe_volumes()

            for volume in response["Volumes"]:
                volume_id = volume["VolumeId"]
                size = volume["Size"]
                volume_type = volume["VolumeType"]
                state = volume["State"]

                # Check for unattached volumes
                if state == "available":
                    monthly_cost = await self._estimate_ebs_cost(size, volume_type)

                    recommendations.append(CostRecommendation(
                        resource_type="EBS",
                        resource_id=volume_id,
                        recommendation_type="unattached",
                        current_cost=monthly_cost,
                        potential_savings=monthly_cost,
                        description=f"EBS volume {volume_id} ({size} GB, {volume_type}) "
                                    f"is not attached to any instance",
                        priority="high",
                        action_required="Delete if no longer needed or create snapshot and delete",
                    ))

            logger.info("ebs_analysis_complete", recommendations=len(recommendations))

        except ClientError as e:
            logger.error("ebs_analysis_failed", error=str(e))

        return recommendations

    async def get_cost_by_service(
        self,
        lookback_days: int = 30,
    ) -> Dict[str, Any]:
        """
        Get cost breakdown by AWS service

        Args:
            lookback_days: Days to analyze

        Returns:
            Cost breakdown by service
        """
        try:
            end_date = datetime.now().date()
            start_date = end_date - timedelta(days=lookback_days)

            response = self.ce_client.get_cost_and_usage(
                TimePeriod={
                    "Start": start_date.isoformat(),
                    "End": end_date.isoformat(),
                },
                Granularity="DAILY",
                Metrics=["UnblendedCost"],
                GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
            )

            services_cost = {}
            total_cost = 0

            for result in response["ResultsByTime"]:
                for group in result["Groups"]:
                    service = group["Keys"][0]
                    cost = float(group["Metrics"]["UnblendedCost"]["Amount"])

                    if service not in services_cost:
                        services_cost[service] = 0

                    services_cost[service] += cost
                    total_cost += cost

            # Sort by cost descending
            sorted_services = sorted(
                services_cost.items(),
                key=lambda x: x[1],
                reverse=True,
            )

            return {
                "total_cost": total_cost,
                "period_days": lookback_days,
                "services": [
                    {
                        "service": service,
                        "cost": cost,
                        "percentage": (cost / total_cost) * 100 if total_cost > 0 else 0,
                    }
                    for service, cost in sorted_services
                ],
            }

        except ClientError as e:
            logger.error("cost_by_service_failed", error=str(e))
            return {"error": str(e)}

    async def _get_ec2_cpu_utilization(
        self,
        instance_id: str,
        lookback_days: int,
    ) -> Dict[str, float]:
        """Get EC2 CPU utilization statistics"""
        try:
            response = self.cloudwatch_client.get_metric_statistics(
                Namespace="AWS/EC2",
                MetricName="CPUUtilization",
                Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
                StartTime=datetime.now() - timedelta(days=lookback_days),
                EndTime=datetime.now(),
                Period=3600,  # 1 hour
                Statistics=["Average", "Maximum"],
            )

            if not response["Datapoints"]:
                return {"average": 0, "maximum": 0}

            avg_cpu = sum(d["Average"] for d in response["Datapoints"]) / len(
                response["Datapoints"]
            )
            max_cpu = max(d["Maximum"] for d in response["Datapoints"])

            return {"average": avg_cpu, "maximum": max_cpu}

        except ClientError as e:
            logger.error("cpu_utilization_fetch_failed", instance=instance_id, error=str(e))
            return {"average": 0, "maximum": 0}

    async def _get_rds_cpu_utilization(
        self,
        db_id: str,
        lookback_days: int,
    ) -> Dict[str, float]:
        """Get RDS CPU utilization statistics"""
        try:
            response = self.cloudwatch_client.get_metric_statistics(
                Namespace="AWS/RDS",
                MetricName="CPUUtilization",
                Dimensions=[{"Name": "DBInstanceIdentifier", "Value": db_id}],
                StartTime=datetime.now() - timedelta(days=lookback_days),
                EndTime=datetime.now(),
                Period=3600,
                Statistics=["Average", "Maximum"],
            )

            if not response["Datapoints"]:
                return {"average": 0, "maximum": 0}

            avg_cpu = sum(d["Average"] for d in response["Datapoints"]) / len(
                response["Datapoints"]
            )
            max_cpu = max(d["Maximum"] for d in response["Datapoints"])

            return {"average": avg_cpu, "maximum": max_cpu}

        except ClientError as e:
            logger.error("rds_cpu_fetch_failed", db_id=db_id, error=str(e))
            return {"average": 0, "maximum": 0}

    async def _get_rds_storage_utilization(
        self,
        db_id: str,
        lookback_days: int,
    ) -> Dict[str, float]:
        """Get RDS storage utilization"""
        try:
            response = self.cloudwatch_client.get_metric_statistics(
                Namespace="AWS/RDS",
                MetricName="FreeStorageSpace",
                Dimensions=[{"Name": "DBInstanceIdentifier", "Value": db_id}],
                StartTime=datetime.now() - timedelta(days=lookback_days),
                EndTime=datetime.now(),
                Period=86400,  # 1 day
                Statistics=["Average"],
            )

            if not response["Datapoints"]:
                return {"free_percentage": 0}

            # Get allocated storage
            db_response = self.rds_client.describe_db_instances(
                DBInstanceIdentifier=db_id
            )
            allocated_gb = db_response["DBInstances"][0]["AllocatedStorage"]

            # Convert bytes to GB
            free_gb = response["Datapoints"][-1]["Average"] / (1024**3)
            free_percentage = (free_gb / allocated_gb) * 100

            return {"free_percentage": free_percentage, "free_gb": free_gb}

        except ClientError as e:
            logger.error("rds_storage_fetch_failed", db_id=db_id, error=str(e))
            return {"free_percentage": 0}

    async def _estimate_instance_cost(self, instance_type: str) -> float:
        """Estimate monthly cost of an EC2 instance (rough estimate)"""
        # This is a simplified cost model - in production, use AWS Pricing API
        cost_map = {
            "t2.micro": 8.5,
            "t2.small": 17,
            "t2.medium": 34,
            "t3.micro": 7.5,
            "t3.small": 15,
            "t3.medium": 30,
            "m5.large": 70,
            "m5.xlarge": 140,
            "m5.2xlarge": 280,
        }
        return cost_map.get(instance_type, 100)  # Default estimate

    async def _estimate_rds_cost(self, instance_class: str) -> float:
        """Estimate monthly cost of an RDS instance"""
        # Simplified cost model
        cost_map = {
            "db.t3.micro": 15,
            "db.t3.small": 30,
            "db.t3.medium": 60,
            "db.m5.large": 140,
            "db.m5.xlarge": 280,
        }
        return cost_map.get(instance_class, 150)

    async def _estimate_ebs_cost(self, size_gb: int, volume_type: str) -> float:
        """Estimate monthly cost of an EBS volume"""
        # Cost per GB per month
        cost_per_gb = {
            "gp2": 0.10,
            "gp3": 0.08,
            "io1": 0.125,
            "io2": 0.125,
            "st1": 0.045,
            "sc1": 0.015,
        }
        rate = cost_per_gb.get(volume_type, 0.10)
        return size_gb * rate
