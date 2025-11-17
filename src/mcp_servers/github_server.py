"""
GitHub MCP Server
Provides tools for querying GitHub deployment information and correlating with metrics.
"""

import os
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

from github import Github, Auth
import structlog

logger = structlog.get_logger(__name__)


class GitHubMCPServer:
    """MCP Server for GitHub integration"""

    def __init__(
        self,
        token: Optional[str] = None,
        org: Optional[str] = None,
    ):
        """
        Initialize GitHub MCP Server

        Args:
            token: GitHub personal access token
            org: GitHub organization name
        """
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.org_name = org or os.getenv("GITHUB_ORG")

        if not self.token:
            raise ValueError("GitHub token is required")

        # Initialize GitHub client
        auth = Auth.Token(self.token)
        self.github = Github(auth=auth)

        if self.org_name:
            self.org = self.github.get_organization(self.org_name)
        else:
            self.org = None

        logger.info("github_mcp_server_initialized", org=self.org_name)

    async def get_recent_deployments(
        self,
        repo_name: str,
        lookback_hours: int = 24,
        environment: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get recent deployments from a GitHub repository

        Args:
            repo_name: Repository name (e.g., "myorg/myapp")
            lookback_hours: Hours to look back
            environment: Filter by environment (e.g., "production")

        Returns:
            List of deployment information
        """
        try:
            repo = self.github.get_repo(repo_name)
            deployments = []

            cutoff_time = datetime.now() - timedelta(hours=lookback_hours)

            for deployment in repo.get_deployments():
                if deployment.created_at < cutoff_time:
                    break

                if environment and deployment.environment != environment:
                    continue

                # Get deployment status
                statuses = list(deployment.get_statuses())
                latest_status = statuses[0] if statuses else None

                deployment_info = {
                    "id": deployment.id,
                    "sha": deployment.sha,
                    "ref": deployment.ref,
                    "environment": deployment.environment,
                    "created_at": deployment.created_at.isoformat(),
                    "creator": deployment.creator.login if deployment.creator else None,
                    "task": deployment.task,
                    "status": latest_status.state if latest_status else "unknown",
                    "description": deployment.description,
                }

                deployments.append(deployment_info)

            logger.info(
                "deployments_retrieved",
                repo=repo_name,
                count=len(deployments),
                environment=environment,
            )

            return deployments

        except Exception as e:
            logger.error("deployment_retrieval_failed", repo=repo_name, error=str(e))
            raise

    async def get_recent_commits(
        self,
        repo_name: str,
        lookback_hours: int = 24,
        branch: str = "main",
    ) -> List[Dict[str, Any]]:
        """
        Get recent commits from a repository

        Args:
            repo_name: Repository name
            lookback_hours: Hours to look back
            branch: Branch name

        Returns:
            List of commit information
        """
        try:
            repo = self.github.get_repo(repo_name)
            commits = []

            cutoff_time = datetime.now() - timedelta(hours=lookback_hours)

            for commit in repo.get_commits(sha=branch):
                if commit.commit.author.date < cutoff_time:
                    break

                commit_info = {
                    "sha": commit.sha,
                    "message": commit.commit.message,
                    "author": commit.commit.author.name,
                    "author_email": commit.commit.author.email,
                    "date": commit.commit.author.date.isoformat(),
                    "url": commit.html_url,
                    "files_changed": len(commit.files) if commit.files else 0,
                    "additions": commit.stats.additions if commit.stats else 0,
                    "deletions": commit.stats.deletions if commit.stats else 0,
                }

                commits.append(commit_info)

            logger.info(
                "commits_retrieved",
                repo=repo_name,
                count=len(commits),
                branch=branch,
            )

            return commits

        except Exception as e:
            logger.error("commit_retrieval_failed", repo=repo_name, error=str(e))
            raise

    async def get_pull_requests(
        self,
        repo_name: str,
        state: str = "closed",
        lookback_hours: int = 24,
    ) -> List[Dict[str, Any]]:
        """
        Get pull requests from a repository

        Args:
            repo_name: Repository name
            state: PR state ("open", "closed", "all")
            lookback_hours: Hours to look back

        Returns:
            List of pull request information
        """
        try:
            repo = self.github.get_repo(repo_name)
            prs = []

            cutoff_time = datetime.now() - timedelta(hours=lookback_hours)

            for pr in repo.get_pulls(state=state, sort="updated", direction="desc"):
                # Check if PR was updated/closed in the lookback window
                relevant_time = pr.closed_at if state == "closed" else pr.updated_at

                if relevant_time and relevant_time < cutoff_time:
                    break

                pr_info = {
                    "number": pr.number,
                    "title": pr.title,
                    "state": pr.state,
                    "author": pr.user.login,
                    "created_at": pr.created_at.isoformat(),
                    "updated_at": pr.updated_at.isoformat() if pr.updated_at else None,
                    "closed_at": pr.closed_at.isoformat() if pr.closed_at else None,
                    "merged": pr.merged,
                    "merged_at": pr.merged_at.isoformat() if pr.merged_at else None,
                    "base_branch": pr.base.ref,
                    "head_branch": pr.head.ref,
                    "additions": pr.additions,
                    "deletions": pr.deletions,
                    "changed_files": pr.changed_files,
                    "url": pr.html_url,
                }

                prs.append(pr_info)

            logger.info(
                "pull_requests_retrieved",
                repo=repo_name,
                count=len(prs),
                state=state,
            )

            return prs

        except Exception as e:
            logger.error("pull_request_retrieval_failed", repo=repo_name, error=str(e))
            raise

    async def correlate_with_timestamp(
        self,
        repo_name: str,
        timestamp: datetime,
        window_minutes: int = 30,
    ) -> Dict[str, Any]:
        """
        Find deployments, commits, and PRs around a specific timestamp

        Args:
            repo_name: Repository name
            timestamp: Timestamp to correlate around
            window_minutes: Time window before/after timestamp

        Returns:
            Correlated events
        """
        try:
            # Calculate lookback from timestamp to now
            now = datetime.now()
            lookback_hours = max(1, int((now - timestamp).total_seconds() / 3600) + 1)

            # Get all events in the lookback window
            deployments = await self.get_recent_deployments(repo_name, lookback_hours)
            commits = await self.get_recent_commits(repo_name, lookback_hours)
            prs = await self.get_pull_requests(repo_name, "closed", lookback_hours)

            # Filter events within the correlation window
            window_start = timestamp - timedelta(minutes=window_minutes)
            window_end = timestamp + timedelta(minutes=window_minutes)

            correlated_deployments = [
                d for d in deployments
                if window_start <= datetime.fromisoformat(d["created_at"]) <= window_end
            ]

            correlated_commits = [
                c for c in commits
                if window_start <= datetime.fromisoformat(c["date"]) <= window_end
            ]

            correlated_prs = [
                pr for pr in prs
                if pr["merged"] and pr["merged_at"]
                and window_start <= datetime.fromisoformat(pr["merged_at"]) <= window_end
            ]

            result = {
                "timestamp": timestamp.isoformat(),
                "window_minutes": window_minutes,
                "deployments": correlated_deployments,
                "commits": correlated_commits,
                "merged_prs": correlated_prs,
                "has_correlation": bool(
                    correlated_deployments or correlated_commits or correlated_prs
                ),
            }

            logger.info(
                "events_correlated",
                repo=repo_name,
                timestamp=timestamp.isoformat(),
                deployments=len(correlated_deployments),
                commits=len(correlated_commits),
                prs=len(correlated_prs),
            )

            return result

        except Exception as e:
            logger.error("correlation_failed", repo=repo_name, error=str(e))
            raise

    async def get_org_repositories(self) -> List[str]:
        """
        Get all repositories in the organization

        Returns:
            List of repository names
        """
        try:
            if not self.org:
                raise ValueError("Organization not configured")

            repos = [repo.full_name for repo in self.org.get_repos()]

            logger.info("repositories_listed", count=len(repos))

            return repos

        except Exception as e:
            logger.error("repository_listing_failed", error=str(e))
            raise
