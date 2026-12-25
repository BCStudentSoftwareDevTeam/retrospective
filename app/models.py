from peewee import *


class GitHubData(BaseModel):
    rawData = TextField()


class GitHubRepository(GitHubData):
    githubId = BigIntegerField(primary_key=True)
    name = CharField()
    fullName = CharField(unique=True)
    defaultBranch = CharField()
    private = BooleanField(default=False)
    createdAt = DateTimeField()
    updatedAt = DateTimeField()


class GitHubUser(GitHubData):
    githubId = BigIntegerField(primary_key=True)
    username = CharField(index=True)
    avatarUrl = TextField(null=True)


class RepositoryContributor(BaseModel):
    repository = ForeignKeyField(GitHubRepository)
    user = ForeignKeyField(GitHubUser)
    contributions = IntegerField(default=0)

    class Meta:
        indexes = (
            (("repository", "user"), True),
        )


class GitHubCommit(GitHubData):
    repository = ForeignKeyField(GitHubRepository)
    author = ForeignKeyField(GitHubUser, null=True)
    sha = CharField()
    message = TextField()
    authoredAt = DateTimeField(index=True)
    committedAt = DateTimeField(index=True)

    class Meta:
        indexes = (
            (("repository", "sha"), True),
        )


class GitHubIssue(GitHubData):
    githubId = BigIntegerField(primary_key=True)
    repository = ForeignKeyField(GitHubRepository)
    author = ForeignKeyField(GitHubUser, null=True)
    number = IntegerField()
    title = CharField()
    state = CharField()
    createdAt = DateTimeField(index=True)
    updatedAt = DateTimeField(index=True)
    closedAt = DateTimeField(null=True, index=True)

    class Meta:
        indexes = (
            (("repository", "number"), True),
        )


class GitHubPullRequest(GitHubData):
    githubId = BigIntegerField(primary_key=True)
    repository = ForeignKeyField(GitHubRepository)
    author = ForeignKeyField(GitHubUser, null=True)
    mergedBy = ForeignKeyField(
        GitHubUser,
        null=True,
        backref="mergedPullRequests"
    )

    number = IntegerField()
    title = CharField()
    state = CharField()
    createdAt = DateTimeField(index=True)
    updatedAt = DateTimeField(index=True)
    closedAt = DateTimeField(null=True)
    mergedAt = DateTimeField(null=True, index=True)

    class Meta:
        indexes = (
            (("repository", "number"), True),
        )


class GitHubReview(GitHubData):
    githubId = BigIntegerField(primary_key=True)
    pullRequest = ForeignKeyField(GitHubPullRequest)
    reviewer = ForeignKeyField(GitHubUser, null=True)
    state = CharField()
    submittedAt = DateTimeField(null=True, index=True)


class IssueResolution(BaseModel):
    issue = ForeignKeyField(GitHubIssue)
    pullRequest = ForeignKeyField(GitHubPullRequest)
    assignee = ForeignKeyField(GitHubUser)
    resolvedAt = DateTimeField(index=True)

    class Meta:
        indexes = (
            (("issue", "pullRequest", "assignee"), True),
        )