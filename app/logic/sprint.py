from datetime import datetime, timezone, timedelta
from app.models import GitHubUser, GitHubRepository, mainDB, UserSprintHistory
from peewee import fn
from requests.exceptions import HTTPError

class Sprint:
    def __init__(self, github, startDate, endDate, repositories):
        self.github = github
        self.startDate = self.normalizeDateTime(startDate)
        self.endDate = self.normalizeDateTime(endDate)
        if self.startDate >= self.endDate:
            raise ValueError("Invalid sprint date range")
        self.repositories = list(repositories)
        if not self.repositories:
            raise ValueError("Select at least one repository")
        self.activity = {}

    def normalizeDateTime(self, value):
        if isinstance(value, str):
            value = datetime.fromisoformat( value.replace("Z", "+00:00") )

        if value.tzinfo is None:
            raise ValueError("Timezone is required")

        return value.astimezone( timezone.utc ).replace(tzinfo=None)

    def formatDateTime(self, value):
        return value.replace( tzinfo=timezone.utc ).isoformat().replace("+00:00", "Z")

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
        activityDate = self.normalizeDateTime(value)
        return self.startDate <= activityDate < self.endDate

    def incrementMetric(self, user, metric, timestamp):
        if not user:
            return

        userId = user["id"]

        if userId not in self.activity:
            return

        if self.withinSprint(timestamp):
            self.activity[userId][metric] += 1

    def collectCommits(self, repo):
        try:
            commits = self.github.getCommits( repo, since=self.formatDateTime(self.startDate), until=self.formatDateTime(self.endDate))

        except HTTPError as error:
            response = error.response
            if ( response is not None and response.status_code == 409 and "empty" in response.text.lower()):
                return
            raise
        for commit in commits:
                    self.incrementMetric(
                        commit.get("author"),
                        "commits",
                        commit["commit"]["committer"]["date"]
                    )

    def collectSprintActivity(self):
        self.activity = {user.githubId: self.initializeSprintMetrics() for user in GitHubUser.select()}

        for repo in GitHubRepository.select():
            self.collectCommits(repo.name)
            self.collectIssues(repo.name)
            self.collectPullRequests(repo.name)
            self.collectReviewComments(repo.name)
        return self.activity

    def collectIssues(self, repo):
        issues = self.github.getIssues(repo, since=self.formatDateTime(self.startDate))

        for issue in issues:
            self.incrementMetric( issue.get("user"), "issueCreated", issue["created_at"])
            if ( issue["state"] == "closed" and issue.get("state_reason") == "completed" ):
                for assignee in issue.get("assignees", []):
                    self.incrementMetric( assignee, "issueSolved", issue.get("closed_at"))

    def collectPullRequests(self, repo):
        pullRequests = self.github.getPullRequests(repo)

        for pr in pullRequests:
            createdAt = self.normalizeDateTime( pr["created_at"] )
            if createdAt >= self.endDate:
                continue
            pullNumber = pr["number"]
            self.incrementMetric(pr.get("user"), "pullRequestsCreated", pr["created_at"])
            if self.withinSprint(pr.get("merged_at")):
                details = self.github.getPullRequest(repo,pullNumber)
                self.incrementMetric( details.get("merged_by"), "pullRequestsMergedByUser", pr["merged_at"] )
            self.collectReviews(repo, pullNumber)
            self.collectPullRequestComments( repo, pullNumber)
            self.collectReviewRequests( repo, pullNumber )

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
            since=self.formatDateTime(self.startDate)
        )

        for comment in comments:
            self.incrementMetric(comment.get("user"), "pullRequestComments", comment["created_at"] )

    def collectReviewComments(self, repo):
        comments = self.github.getReviewComments( repo, since=self.formatDateTime(self.startDate) )

        for comment in comments:
            self.incrementMetric( comment.get("user"), "reviewComments", comment["created_at"] )

    def collectReviewRequests(self, repo, pullNumber):
        timeline = self.github.getPullRequestTimeline( repo, pullNumber )

        for event in timeline:
            if event.get("event") != "review_requested":
                continue
            self.incrementMetric(event.get("requested_reviewer"), "reviewsRequested", event.get("created_at") )

    def collectRepositoryActivity(self, repository):
            self.activity = {
                user.githubId: self.initializeSprintMetrics()
                for user in GitHubUser.select()
            }

            self.collectCommits(repository.name)
            self.collectIssues(repository.name)
            self.collectPullRequests(repository.name)
            self.collectReviewComments(repository.name)

            return self.activity

    def saveHistory(self):
        activity = self.collectSprintActivity(repository)

        with mainDB.atomic():
            for userId, metrics in activity.items():
                UserSprintHistory.insert(user=userId, repository=repository.githubId, startDate=self.startDate, endDate=self.endDate, **metrics
                ).on_conflict( preserve=[ getattr(UserSprintHistory, field) for field in metrics ]
                ).execute()
        return activity

    def getAggregatedActivity(self, excludedUsers=None):
        excludedUsers = { int(userId) for userId in (excludedUsers or [])}
        repositoryIds = [ repository.githubId for repository in self.repositories]
        metricFields = self.initializeSprintMetrics()
        results = {
            user.githubId: {
                "githubId": str(user.githubId),
                "username": user.username,
                **self.initializeSprintMetrics()
            }
            for user in GitHubUser.select()
            if user.githubId not in excludedUsers
        }
        aggregatedFields = [
            fn.SUM(
                getattr(UserSprintHistory, field)
            ).alias(field)
            for field in metricFields
        ]
        histories = (
            UserSprintHistory
            .select(UserSprintHistory.user, *aggregatedFields )
            .where(
                (UserSprintHistory.repository.in_(repositoryIds)) &(UserSprintHistory.startDate == self.startDate ) &
                ( UserSprintHistory.endDate == self.endDate)
            )
            .group_by(UserSprintHistory.user)
            .dicts()
        )

        for history in histories:
            userId = history["user"]
            if userId not in results:
                continue
            for field in metricFields:
                results[userId][field] = int(
                    history[field] or 0
                )
        return sorted( results.values(), key=lambda user: user["username"].lower() )
