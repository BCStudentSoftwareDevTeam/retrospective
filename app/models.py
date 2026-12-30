from peewee import *
from app import app
import os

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

class GitHubUser(baseModel):
    githubId = BigIntegerField(primary_key=True)
    username = CharField(index=True)
    url = TextField(null=True)

class UserSprintHistory(baseModel):
    user = ForeignKeyField(GitHubUser, backref="sprintHistory")
    repository = ForeignKeyField(GitHubRepository, backref="sprintHistory")
    startDate = DateTimeField()
    endDate = DateTimeField()
    commits = IntegerField(default=0)
    issueCreated = IntegerField(default=0)
    issueSolved = IntegerField(default=0)
    pullRequestsCreated = IntegerField(default=0)
    pullRequestsMergedByUser = IntegerField(default=0)
    pullRequestsReviewed = IntegerField(default=0)
    pullRequestComments = IntegerField(default=0)
    reviewComments = IntegerField(default=0)
    reviewsRequested = IntegerField(default=0)
    class Meta:
        primary_key = CompositeKey(
            "user",
            "repository",
            "startDate",
            "endDate"
        )

class GitHubSyncStatus(baseModel):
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