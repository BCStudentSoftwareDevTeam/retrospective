from datetime import datetime
from zoneinfo import ZoneInfo
from flask import render_template, jsonify, request, current_app
from app.controllers import main_bp
from app.models import GitHubRepository, GitHubUser
from app.logic.importGithubData import GitHub
from app.logic.syncGithubData import GitHubSync
from app.logic.sprint import Sprint
from app.models import GitHubSyncStatus

@main_bp.route("/")
@main_bp.route("/main/")
def populate():
    return render_template("landingPage.html")

@main_bp.route("/api/retrospective/options")
def getRetrospectiveOptions():
    config = current_app.config.get(
        "retrospective",
        {}
    )
    defaultExcludedUsers = {
        username.lower()
        for username in config.get(
            "defaultExcludedUsers",
            []
        )
    }

    repositories = (
        GitHubRepository
        .select()
        .order_by(GitHubRepository.name)
    )

    users = (
        GitHubUser
        .select()
        .order_by(GitHubUser.username)
    )
    organization = current_app.config["github"]["organization"]

    syncStatuses = list(
        GitHubSyncStatus.select().where(
            (GitHubSyncStatus.scopeKey == organization) &
            (
                GitHubSyncStatus.dataType.in_(
                    ["repositories", "members"]
                )
            )
        )
    )

    statuses = {
        status.dataType: status.status
        for status in syncStatuses
    }

    syncing = any(
        statuses.get(dataType) in (None, "pending", "running")
        for dataType in ["repositories", "members"]
    )

    syncFailed = any(
        status == "failed"
        for status in statuses.values()
    )
    return jsonify({
        "timezone": config.get(
            "timezone",
            "America/New_York"
        ),
        "syncing": syncing,
        "syncFailed": syncFailed,
        "repositories": [
            {
                "githubId": str(repository.githubId),
                "name": repository.name,
                "private": repository.private
            }
            for repository in repositories
        ],

        "contributors": [
            {
                "githubId": str(user.githubId),
                "username": user.username,
                "url": user.url,
                "defaultExcluded": (
                    user.username.lower()
                    in defaultExcludedUsers
                )
            }
            for user in users
        ]
    })


@main_bp.route("/api/github/sync", methods=["POST"])
def syncGitHub():
    github = GitHub()

    try:
        githubSync = GitHubSync(github)

        githubSync.syncAll()

        return jsonify({
            "success": True,
            "repositories": GitHubRepository.select().count(),
            "contributors": GitHubUser.select().count()
        })

    except Exception:
        current_app.logger.exception(
            "GitHub synchronization failed"
        )

        return jsonify({
            "success": False,
            "message": "GitHub synchronization failed."
        }), 500

    finally:
        github.session.close()


@main_bp.route("/api/sprint/generate", methods=["POST"])
def generateSprint():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "message": "Invalid request."
        }), 400

    try:
        sprintName = data["sprintName"].strip()

        if not sprintName:
            raise ValueError("Sprint name is required.")

        timezoneName = current_app.config.get(
            "retrospective",
            {}
        ).get(
            "timezone",
            "America/New_York"
        )

        sprintTimezone = ZoneInfo(timezoneName)

        startDate = datetime.fromisoformat(
            data["startDateTime"]
        )

        endDate = datetime.fromisoformat(
            data["endDateTime"]
        )

        if startDate.tzinfo or endDate.tzinfo:
            raise ValueError(
                "Expected local date and time."
            )

        startDate = startDate.replace(
            tzinfo=sprintTimezone
        )

        endDate = endDate.replace(
            tzinfo=sprintTimezone
        )

        if startDate >= endDate:
            raise ValueError(
                "End date must be after start date."
            )

        if not isinstance(data["repositories"], list):
            raise ValueError(
                "Invalid repository selection."
            )

        if not isinstance(
            data.get("excludedUsers", []),
            list
        ):
            raise ValueError(
                "Invalid contributor selection."
            )

        repositoryIds = {
            int(repositoryId)
            for repositoryId in data["repositories"]
        }

        excludedUsers = {
            int(userId)
            for userId in data.get(
                "excludedUsers",
                []
            )
        }

        if not repositoryIds:
            raise ValueError(
                "Select at least one repository."
            )

        repositories = list(
            GitHubRepository.select().where(
                GitHubRepository.githubId.in_(
                    repositoryIds
                )
            )
        )

        if len(repositories) != len(repositoryIds):
            raise ValueError(
                "One or more repositories are invalid."
            )

        userIds = {
            user.githubId
            for user in GitHubUser.select()
        }

        if not excludedUsers.issubset(userIds):
            raise ValueError(
                "One or more contributors are invalid."
            )

        if not userIds - excludedUsers:
            raise ValueError(
                "At least one contributor must be included."
            )

    except (KeyError, ValueError, TypeError, AttributeError) as error:
        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    github = GitHub()

    try:
        githubSync = GitHubSync(github)

        sprint = Sprint(
            github=github,
            startDate=startDate,
            endDate=endDate,
            repositories=repositories
        )

        results = githubSync.syncSprint(
            sprint,
            excludedUsers=excludedUsers
        )

        return jsonify({
            "success": True,
            "sprintName": sprintName,
            "startDateTime": data["startDateTime"],
            "endDateTime": data["endDateTime"],
            "timezone": timezoneName,

            "repositories": [
                {
                    "githubId": str(repository.githubId),
                    "name": repository.name
                }
                for repository in repositories
            ],

            "excludedUsers": [
                str(userId)
                for userId in sorted(excludedUsers)
            ],

            "results": results
        })

    except Exception:
        current_app.logger.exception(
            "Sprint generation failed"
        )

        return jsonify({
            "success": False,
            "message": "Unable to generate retrospective."
        }), 500

    finally:
        github.session.close()
