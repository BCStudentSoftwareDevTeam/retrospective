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

class UserSprintHistory(baseModel):
    user = ForeignKeyField(GitHubUser, backref="sprintHistory")
    startDate = DateField()
    endDate = DateField()

    # Development
    commits = JSONField(default=list)
    issueCreated = JSONField(default=list)
    issueSolved = JSONField(default=list)
    pullRequestsCreated = JSONField(default=list)
    pullRequestsMergedByUser = JSONField(default=list)
    pullRequestsReviewed = JSONField(default=list)
    pullRequestComments = JSONField(default=list)
    reviewComments = JSONField(default=list)
    reviewsRequested = JSONField(default=list)

    class Meta:
        primary_key = CompositeKey(
            "user",
            "startDate",
            "endDate"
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