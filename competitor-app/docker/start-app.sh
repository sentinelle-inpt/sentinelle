#!/bin/sh
# The first start copies the snapshot, if there is one. Later starts keep the data of the volume.
set -e
if [ ! -f "$APP_DB" ] && [ -f /seed/app.db ]; then
  cp /seed/app.db "$APP_DB.new" && mv "$APP_DB.new" "$APP_DB"
  echo "Data copied from the snapshot."
fi
exec node_modules/.bin/next start -H 0.0.0.0 -p 3000
