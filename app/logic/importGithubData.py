import yaml
import requests

from datetime import datetime, timezone, timedelta
from collections import defaultdict


class GitHub:
    def __init__(self):
        with open("app/config/secret_config.yaml", "r") as f: # this should be more dynamic
            config = yaml.safe_load(f)
        
        self.token = config["github"]["token"]
        self.organization = config["github"]["organization"]
        self.baseUrl = "https://api.github.com"
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/vnd.github+json"
        }

    def pullData(self, endpoint, **params):
        url = f"{self.baseUrl}/{endpoint}"
        params.setdefault("per_page", 100)

        data = []

        while url:
            response = requests.get(
                url,
                headers=self.headers,
                params=params,
                timeout=30
            )

            response.raise_for_status()
            data.extend(response.json())

            url = response.links.get("next", {}).get("url")
            params = {}

        return data

    def getRepositories(self, **params):
        return self.pullData(f"orgs/{self.organization}/repos", **params)

    def getMembers(self, **params):
        return self.pullData(f"orgs/{self.organization}/members", **params)

    def getCommits(self, repo, **params):
        return self.pullData(f"repos/{self.organization}/{repo}/commits", **params)

    def getPullRequests(self, repo, **params):
        params.setdefault("state", "all")

        return self.pullData(f"repos/{self.organization}/{repo}/pulls", **params)

    def getReviews(self, repo, pullNumber, **params):
        return self.pullData(
            f"repos/{self.organization}/{repo}/pulls/{pullNumber}/reviews",
            **params
        )

    def getIssues(self, repo, **params):
        params.setdefault("state", "all")

        issues = self.pullData(f"repos/{self.organization}/{repo}/issues",**params)

        return [issue for issue in issues if "pull_request" not in issue]

    def getReviewComments(self, repo, **params):
        return self.pullData(f"repos/{self.organization}/{repo}/pulls/comments", **params)

    def initializeSprintMetrics(self):
        return {
            "commits": 0,
            "issueCreated": 0,
            "issueSolved": 0,
            "pullRequestsCreated": 0,
            "pullRequestsMergedByUser": 0,
            "pullRequestsReviewed": 0,
            "pullRequestComments": 0,
            "reviewComments": 0,
            "reviewsRequested": 0
        }

    def withinSprint(self, value, startDate, endDate):
        if not value:
            return False

        activityDate = self.parseDateTime(value).date()

        return startDate <= activityDate <= endDate

    def collectCommits(self, repo, startDate, endDate, activity):
        commits = self.getCommits(
            repo,
            since=f"{startDate}T00:00:00Z",
            until=f"{endDate + timedelta(days=1)}T00:00:00Z"
        )

        for commit in commits:
            author = commit.get("author")

            if not author:
                continue

            userId = author["id"]
            committedAt = commit["commit"]["committer"]["date"]

            if userId in activity and self.withinSprint(
                committedAt, startDate, endDate
            ):
                activity[userId]["commits"] += 1

    def collectSprintActivity(self, startDate, endDate):
        activity = {
            user.githubId: self.initializeSprintMetrics()
            for user in GitHubUser.select()
        }

        for repo in GitHubRepository.select():
            self.collectCommits(
                repo.name,
                startDate,
                endDate,
                activity
            )

        return activity
