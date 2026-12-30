#!/bin/bash

set -e

########### Environment Check ###########

if [ "$APP_ENV" != "development" ]; then
    echo "Database reset is only allowed in development."
    exit 1
fi

cd "$(dirname "$0")"

########### Confirmation ###########

echo "This will delete all data in the retrospective database."
read -r -p "Continue? [y/N] " CONFIRM

if [ "$CONFIRM" != "y" ]; then
    echo "Database reset cancelled."
    exit 1
fi

########### Recreate Database Schema ###########

echo "Dropping database"

mysql -u root -p <<'SQL'

DROP DATABASE IF EXISTS `retrospective`;

CREATE DATABASE `retrospective`
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'retro_user'@'localhost'
    IDENTIFIED BY 'password';

ALTER USER 'retro_user'@'localhost'
    IDENTIFIED BY 'password';

GRANT ALL PRIVILEGES ON `retrospective`.*
    TO 'retro_user'@'localhost';

SQL

########### Create Database Objects ###########

echo "Creating database tables"

SKIP_GITHUB_SYNC=1 python3 -m database.createTables

echo "Database reset completed successfully."