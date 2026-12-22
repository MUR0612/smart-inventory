#!/bin/bash
# Test stacks only: lets migration tests create and drop databases named dcms_test_*.
MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql --protocol=socket -uroot <<SQL
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, ALTER, DROP, INDEX, REFERENCES
  ON \`dcms\\_test\\_%\`.* TO '${DCMS_DB_MIGRATOR_USER}'@'%' WITH GRANT OPTION;
SQL
