import yaml
import requests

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

    def getPullRequest(self, repo, pullNumber):
        url = (
            f"{self.baseUrl}/repos/{self.organization}/"
            f"{repo}/pulls/{pullNumber}"
        )

        response = requests.get(url, headers=self.headers, timeout=30)
        response.raise_for_status()
        return response.json()

    def getPullRequestComments(self, repo, pullNumber, **params):
        return self.pullData(f"repos/{self.organization}/{repo}/issues/{pullNumber}/comments", **params)

    def getPullRequestTimeline(self, repo, pullNumber, **params):
        return self.pullData(f"repos/{self.organization}/{repo}/issues/{pullNumber}/timeline", **params)

    