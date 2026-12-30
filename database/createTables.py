from app.models import (
    mainDB,
    GitHubRepository,
    GitHubUser,
    UserSprintHistory,
    GitHubSyncStatus
)


def createTables():
    with mainDB.connection_context():
        mainDB.create_tables([
            GitHubRepository,
            GitHubUser,
            UserSprintHistory,
            GitHubSyncStatus
        ], safe=True)

    print("Database tables created successfully.")


if __name__ == "__main__":
    createTables()