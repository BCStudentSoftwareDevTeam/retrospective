from datetime import datetime, timezone, timedelta
from app.models import GitHubUser, GitHubRepository, mainDB, UserSprintHistory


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
            self.collectIssues(repo.name)
            self.collectPullRequests(repo.name)
            self.collectReviewComments(repo.name)
        return self.activity

    def collectIssues(self, repo):
        issues = self.github.getIssues(repo, since=f"{self.startDate}T00:00:00Z")

        for issue in issues:
            author = issue.get("user")

            if (author and author["id"] in self.activity and self.withinSprint(issue["created_at"])):
                self.activity[author["id"]]["issueCreated"] += 1

            if (issue["state"] == "closed" and issue.get("state_reason") == "completed" and self.withinSprint(issue["closed_at"])):
                for assignee in issue.get("assignees", []):
                    userId = assignee["id"]

                    if userId in self.activity:
                        self.activity[userId]["issueSolved"] += 1

    def collectPullRequests(self, repo):
        pullRequests = self.github.getPullRequests(repo)

        for pr in pullRequests:
            author = pr.get("user")
            pullNumber = pr["number"]

            if (author and author["id"] in self.activity and self.withinSprint(pr["created_at"]) ):
                self.activity[author["id"]]["pullRequestsCreated"] += 1

            if self.withinSprint(pr.get("merged_at")):
                details = self.github.getPullRequest(repo, pullNumber)

                mergedBy = details.get("merged_by")

                if mergedBy and mergedBy["id"] in self.activity:
                    self.activity[mergedBy["id"]]["pullRequestsMergedByUser"] += 1

            self.collectReviews(repo, pullNumber)
            self.collectPullRequestComments(repo, pullNumber)
            self.collectReviewRequests(repo, pullNumber)        

    def collectReviews(self, repo, pullNumber):
        reviews = self.github.getReviews(repo, pullNumber)
        reviewers = set()

        for review in reviews:
            reviewer = review.get("user")

            if not reviewer:
                continue

            if review["state"] == "PENDING":
                continue

            if self.withinSprint(review.get("submitted_at")):
                reviewers.add(reviewer["id"])

        for userId in reviewers:
            if userId in self.activity:
                self.activity[userId]["pullRequestsReviewed"] += 1

    def collectPullRequestComments(self, repo, pullNumber):
        comments = self.github.getPullRequestComments(
            repo,
            pullNumber,
            since=f"{self.startDate}T00:00:00Z"
        )

        for comment in comments:
            author = comment.get("user")

            if (author and author["id"] in self.activity and self.withinSprint(comment["created_at"]) ):
                self.activity[author["id"]]["pullRequestComments"] += 1

    def collectReviewComments(self, repo):
        comments = self.github.getReviewComments( repo, since=f"{self.startDate}T00:00:00Z" )

        for comment in comments:
            author = comment.get("user")

            if ( author and author["id"] in self.activity and self.withinSprint(comment["created_at"]) ):
                self.activity[author["id"]]["reviewComments"] += 1

    def collectReviewRequests(self, repo, pullNumber):
        timeline = self.github.getPullRequestTimeline( repo, pullNumber )

        for event in timeline:
            if event.get("event") != "review_requested":
                continue

            if not self.withinSprint(event.get("created_at")):
                continue

            reviewer = event.get("requested_reviewer")

            if reviewer and reviewer["id"] in self.activity:
                self.activity[reviewer["id"]]["reviewsRequested"] += 1

    def saveHistory(self):
        activity = self.collectSprintActivity()

        with mainDB.atomic():
            for userId, metrics in activity.items():
                UserSprintHistory.insert(user=userId, startDate=self.startDate, endDate=self.endDate, **metrics
                ).on_conflict( preserve=[ getattr(UserSprintHistory, field) for field in metrics ]
                ).execute()

        return activity