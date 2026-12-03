#!/usr/bin/env bash
# Create the schema, views, routines and demo data from the scripts in sql/.
# Reads credentials from .env in the project root.
#
#   ./tools/setup_db.sh          # build everything (destroys and rebuilds tables)
#   ./tools/setup_db.sh --check  # just verify the connection
set -euo pipefail

cd "$(dirname "$0")/.."
set -a
# shellcheck disable=SC1091
source .env
set +a

MYSQL=(mysql --default-character-set=utf8mb4 -h "${DB_HOST:-127.0.0.1}" -P "${DB_PORT:-3306}" -u "${DB_USER}" -p"${DB_PASSWORD}")

echo "→ connecting as ${DB_USER} to ${DB_HOST}:${DB_PORT}"
"${MYSQL[@]}" -e "SELECT VERSION() AS mysql_version;" || {
  echo
  echo "✗ Could not connect. Check DB_USER / DB_PASSWORD in .env."
  exit 1
}

if [[ "${1:-}" == "--check" ]]; then
  echo "✓ connection ok"
  exit 0
fi

for f in sql/01_schema.sql sql/02_views.sql sql/03_routines.sql sql/04_seed.sql; do
  echo "→ $f"
  "${MYSQL[@]}" < "$f"
done

echo "→ flagging dormant items (cursor procedure)"
"${MYSQL[@]}" -e "USE amoire; CALL sp_flag_dormant(1, 90); CALL sp_flag_dormant(2, 90);"

echo "→ verifying"
"${MYSQL[@]}" -e "USE amoire;
  SELECT 'tables' AS what, COUNT(*) AS n FROM information_schema.tables WHERE table_schema='amoire'
  UNION ALL SELECT 'items', COUNT(*) FROM clothing_item
  UNION ALL SELECT 'outfits', COUNT(*) FROM outfit
  UNION ALL SELECT 'wear rows', COUNT(*) FROM wear_history
  UNION ALL SELECT 'dormant flags', COUNT(*) FROM dormant_item;"

echo "✓ database ready"
