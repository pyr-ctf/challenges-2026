#!/bin/sh
# Givrex Boreal 4.2 - login
echo "Content-Type: text/html"
echo ""
if [ "$REQUEST_METHOD" = "POST" ]; then
  read -r body
  user=$(echo "$body" | sed -n 's/.*user=\([^&]*\).*/\1/p')
  pass=$(echo "$body" | sed -n 's/.*pass=\([^&]*\).*/\1/p')
  if /usr/local/bin/gbcheck "$user" "$pass"; then
    echo "<meta http-equiv='refresh' content='0;url=/cgi-bin/status.cgi'>"
    exit 0
  fi
fi
cat /var/www/htdocs/login.html
