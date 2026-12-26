from peewee import *
from app import app

def getMySQLDB():
    if os.environ.get("USING_CONTAINER", False):
        app.config['db']['host'] = 'db'
    else:
        app.config["db"]["host"] = "localhost"
    db_cfg = app.config['db']
    theDB = MySQLDatabase(db_cfg['name'], host = db_cfg['host'], user = db_cfg['username'], passwd = db_cfg['password'])
    return theDB

mainDB = getMySQLDB() # MySQL (current)

class baseModel(Model):
    class Meta:
        database = mainDB


class GitHubRepository(baseModel):
    githubId = BigIntegerField(primary_key=True)
    name = CharField()
    fullName = CharField(unique=True)
    defaultBranch = CharField()
    private = BooleanField(default=False)
    createdAt = DateTimeField()
    updatedAt = DateTimeField()
    rawData = TextField()


class GitHubUser(baseModel):
    githubId = BigIntegerField(primary_key=True)
    username = CharField(index=True)
    avatarUrl = TextField(null=True)
    rawData = TextField()


class RepositoryContributor(baseModel):
    repository = ForeignKeyField(GitHubRepository)
    user = ForeignKeyField(GitHubUser)
    contributions = IntegerField(default=0)

    class Meta:
        indexes = (
            (("repository", "user"), True),
        )


class GitHubCommit(baseModel):
    repository = ForeignKeyField(GitHubRepository)
    author = ForeignKeyField(GitHubUser, null=True)
    sha = CharField()
    message = TextField()
    authoredAt = DateTimeField(index=True)
    committedAt = DateTimeField(index=True)
    rawData = TextField()

    class Meta:
        indexes = (
            (("repository", "sha"), True),
        )


class GitHubIssue(baseModel):
    githubId = BigIntegerField(primary_key=True)
    repository = ForeignKeyField(GitHubRepository)
    author = ForeignKeyField(GitHubUser, null=True)
    number = IntegerField()
    title = CharField()
    state = CharField()
    createdAt = DateTimeField(index=True)
    updatedAt = DateTimeField(index=True)
    closedAt = DateTimeField(null=True, index=True)
    rawData = TextField()

    class Meta:
        indexes = (
            (("repository", "number"), True),
        )


class GitHubPullRequest(baseModel):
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
    rawData = TextField()

    class Meta:
        indexes = (
            (("repository", "number"), True),
        )


class GitHubReview(baseModel):
    githubId = BigIntegerField(primary_key=True)
    pullRequest = ForeignKeyField(GitHubPullRequest)
    reviewer = ForeignKeyField(GitHubUser, null=True)
    state = CharField()
    submittedAt = DateTimeField(null=True, index=True)
    rawData = TextField()


class IssueResolution(baseModel):
    issue = ForeignKeyField(GitHubIssue)
    pullRequest = ForeignKeyField(GitHubPullRequest)
    assignee = ForeignKeyField(GitHubUser)
    resolvedAt = DateTimeField(index=True)

    class Meta:
        indexes = (
            (("issue", "pullRequest", "assignee"), True),
        )


class GitHubSync(baseModel):
    scopeKey = CharField()
    dataType = CharField()

    coveredFrom = DateTimeField(null=True)
    coveredThrough = DateTimeField(null=True)
    lastSuccessfulSync = DateTimeField(null=True)

    status = CharField(default="pending")

    class Meta:
        indexes = (
            (("scopeKey", "dataType"), True),
        )