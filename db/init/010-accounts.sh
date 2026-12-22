#!/bin/bash
# Runs once, when the MySQL data directory is created. Creates the two network
# accounts; root can only connect from inside the container.
# The application account starts without any rights. The migration command grants
# them table by table; its own GRANT OPTION is limited to this one database.
# The image may source or execute this file, so everything stays in a subshell.
(
  set -euo pipefail

  require() {
    [[ "${!1:-}" =~ $2 ]] || { echo "dcms-accounts: $1 is missing or invalid" >&2; exit 1; }
  }
  # These patterns also make the values safe to place in the SQL below.
  for name in MYSQL_DATABASE DCMS_DB_APP_USER DCMS_DB_MIGRATOR_USER; do
    require "$name" '^[a-z][a-z0-9_]{0,31}$'
  done
  for name in DCMS_DB_APP_PASSWORD DCMS_DB_MIGRATOR_PASSWORD; do
    require "$name" '^[A-Za-z0-9_-]{32,128}$'
  done

  MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --protocol=socket -uroot <<SQL
CREATE USER '${DCMS_DB_APP_USER}'@'%' IDENTIFIED WITH caching_sha2_password BY '${DCMS_DB_APP_PASSWORD}'
  REQUIRE SSL WITH MAX_USER_CONNECTIONS 15;
CREATE USER '${DCMS_DB_MIGRATOR_USER}'@'%' IDENTIFIED WITH caching_sha2_password BY '${DCMS_DB_MIGRATOR_PASSWORD}'
  REQUIRE SSL WITH MAX_USER_CONNECTIONS 5;
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES
  ON \`${MYSQL_DATABASE}\`.* TO '${DCMS_DB_MIGRATOR_USER}'@'%' WITH GRANT OPTION;
SQL
  echo "dcms-accounts: application and migration accounts created"
)
