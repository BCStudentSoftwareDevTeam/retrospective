from datetime import datetime, timezone, timedelta
from app.models import GitHubUser, GitHubRepository


class Sprint:
    def __init__(self, github, startDate, endDate):
        if startDate > endDate:
            raise ValueError("Invalid sprint date range")

        self.github = github
        self.startDate = startDate
        self.endDate = endDate
        self.activity = {}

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

    def withinSprint(self, value):
        if not value:
            return False
        activityDate = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc).date()

        return self.startDate <= activityDate <= self.endDate

    def collectCommits(self, repo):
        commits = self.github.getCommits(
            repo,
            since=f"{self.startDate}T00:00:00Z",
            until=f"{self.endDate + timedelta(days=1)}T00:00:00Z"
        )
        for commit in commits:
            author = commit.get("author")
            if not author:
                continue
            userId = author["id"]
            committedAt = commit["commit"]["committer"]["date"]
            if userId in self.activity and self.withinSprint(committedAt):
                self.activity[userId]["commits"] += 1

    def collectSprintActivity(self):
        self.activity = {user.githubId: self.initializeSprintMetrics() for user in GitHubUser.select()}

        for repo in GitHubRepository.select():
            self.collectCommits(repo.name)

        return self.activity