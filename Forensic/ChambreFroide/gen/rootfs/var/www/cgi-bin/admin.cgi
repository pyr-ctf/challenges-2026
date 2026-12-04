#!/bin/sh
# Givrex Boreal 4.2 - administration (acces local ou session admin)
echo "Content-Type: text/html"
echo ""
# reverse proxy interne : on fait confiance a l'IP annoncee
client="${HTTP_X_FORWARDED_FOR:-$REMOTE_ADDR}"
if [ "$client" != "127.0.0.1" ] && ! /usr/local/bin/gbcheck-session "$HTTP_COOKIE"; then
  echo "<h1>401</h1>"
  exit 0
fi
case "$QUERY_STRING" in
  page=diag) cat /var/www/htdocs/diag.html ;;
  *) cat /var/www/htdocs/admin.html ;;
esac
