import yaml
import requests

from datetime import datetime, timezone, timedelta
from collections import defaultdict

from app import app
from app.models import mainDB, GitHubRepository, GitHubUser, UserSprintHistory, GitHubSync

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

    def parseDateTime(self, value):
        if value is None:
            return None
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)

    def syncRepositories(self):
        repositories = self.getRepositories()
        with mainDB.atomic():
            for repo in repositories:
                GitHubRepository.insert(githubId=repo["id"], name=repo["name"], defaultBranch=repo["default_branch"], private=repo["private"], createdAt=self.parseDateTime(repo["created_at"]), updatedAt=self.parseDateTime(repo["updated_at"])
                ).on_conflict(preserve=[GitHubRepository.name, GitHubRepository.defaultBranch, GitHubRepository.private, GitHubRepository.updatedAt]
                ).execute()

    def syncMembers(self):
        members = self.getMembers()

        with mainDB.atomic():
            for member in members:
                GitHubUser.insert(githubId=member["id"], username=member["login"], url=member["html_url"]
                ).on_conflict(preserve=[GitHubUser.username, GitHubUser.url]
                ).execute()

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