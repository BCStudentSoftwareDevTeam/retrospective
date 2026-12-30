from datetime import datetime, timezone
from app.models import mainDB, GitHubRepository, GitHubUser, GitHubSyncStatus
from threading import Thread
from flask import current_app

class GitHubSync:
    def __init__(self, github):
        self.github = github

    def parseDateTime(self, value):
        if value is None:
            return None

        return datetime.fromisoformat( value.replace("Z", "+00:00")).astimezone( timezone.utc).replace(tzinfo=None)

    def syncRepositories(self):
        repositories = self.github.getRepositories()
        with mainDB.atomic():
            for repo in repositories:
                GitHubRepository.insert(githubId=repo["id"], name=repo["name"], defaultBranch=repo["default_branch"], private=repo["private"],
                    createdAt=self.parseDateTime(
                        repo["created_at"] ),
                    updatedAt=self.parseDateTime(
                        repo["updated_at"]
                    )
                ).on_conflict(
                    preserve=[GitHubRepository.name, GitHubRepository.defaultBranch, GitHubRepository.private, GitHubRepository.updatedAt]
                ).execute()

    def syncMembers(self):
        members = self.github.getMembers()
        with mainDB.atomic():
            for member in members:
                GitHubUser.insert( githubId=member["id"], username=member["login"], url=member["html_url"]
                ).on_conflict( preserve=[ GitHubUser.username, GitHubUser.url ]
                ).execute()

    def syncAll(self):
        self.sync( self.github.organization, "repositories", self.syncRepositories )
        self.sync(self.github.organization, "members",self.syncMembers)

    def sync(self, scopeKey, dataType, syncMethod, coveredFrom=None, coveredThrough=None):
        status, created = GitHubSyncStatus.get_or_create( scopeKey=scopeKey, dataType=dataType)
        status.status = "running"
        status.save()
        try:
            result = syncMethod()
            status.coveredFrom = coveredFrom
            status.coveredThrough = coveredThrough
            status.lastSuccessfulSync = datetime.now(timezone.utc).replace(tzinfo=None)
            status.status = "completed"
            status.save()
            return result
        except Exception:
            status.status = "failed"
            status.save()
            raise

    def getSprintScopeKey(self, sprint, repository):
        return (
            f"{self.github.organization}:"
            f"{repository.githubId}:"
            f"{sprint.startDate.isoformat()}:"
            f"{sprint.endDate.isoformat()}"
        )

    def isSprintSynced(self, sprint, repository):
        scopeKey = self.getSprintScopeKey( sprint, repository)
        status = GitHubSyncStatus.get_or_none((GitHubSyncStatus.scopeKey == scopeKey) & (GitHubSyncStatus.dataType == "sprintHistory"))
        if status is None:
            return False
        return (
            status.status == "completed"
            and status.coveredFrom == sprint.startDate
            and status.coveredThrough == sprint.endDate
            and status.lastSuccessfulSync is not None
            and status.lastSuccessfulSync >= sprint.endDate
        )

    def syncRepositorySprint( self, sprint, repository, force=False):
        if not force and self.isSprintSynced( sprint, repository):
            return
        scopeKey = self.getSprintScopeKey( sprint, repository)
        return self.sync(scopeKey=scopeKey, dataType="sprintHistory", syncMethod=lambda: sprint.saveHistory(repository),coveredFrom=sprint.startDate,coveredThrough=sprint.endDate)

    def syncSprint(self, sprint, excludedUsers=None, force=False):
        for repository in sprint.repositories:
            self.syncRepositorySprint( sprint, repository, force=force)
        return sprint.getAggregatedActivity(excludedUsers=excludedUsers)

    def syncInBackground(self):
        application = current_app._get_current_object()

        def backgroundSync():
            with application.app_context():
                try:
                    with mainDB.connection_context():
                        self.syncAll()
                    application.logger.info("GitHub metadata synchronization completed.")
                except Exception:
                    application.logger.exception("GitHub metadata synchronization failed.")
                finally:
                    self.github.session.close()
        thread = Thread(target=backgroundSync, daemon=True)
        thread.start()
        return thread