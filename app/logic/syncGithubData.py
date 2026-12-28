from datetime import datetime, timezone
from app.models import mainDB, GitHubRepository, GitHubUser

class GitHubSync:
    def __init__(self, github):
        self.github = github

    def parseDateTime(self, value):
        if value is None:
            return None
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc).replace(tzinfo=None)

    def syncRepositories(self):
        repositories = self.github.getRepositories()
        with mainDB.atomic():
            for repo in repositories:
                GitHubRepository.insert(githubId=repo["id"], name=repo["name"], defaultBranch=repo["default_branch"], private=repo["private"], createdAt=self.parseDateTime(repo["created_at"]), updatedAt=self.parseDateTime(repo["updated_at"])
                ).on_conflict(preserve=[GitHubRepository.name, GitHubRepository.defaultBranch, GitHubRepository.private, GitHubRepository.updatedAt]
                ).execute()   

    def syncMembers(self):
        members = self.github.getMembers()

        with mainDB.atomic():
            for member in members:
                GitHubUser.insert(githubId=member["id"], username=member["login"], url=member["html_url"]
                ).on_conflict(preserve=[GitHubUser.username, GitHubUser.url]
                ).execute()   

    def syncAll(self):
        self.syncRepositories()
        self.syncMembers()