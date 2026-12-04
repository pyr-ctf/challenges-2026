#!/bin/sh
# Givrex Boreal 4.2 - diagnostic reseau
echo "Content-Type: text/html"
echo ""
read -r body
action=$(echo "$body" | sed -n 's/.*action=\([^&]*\).*/\1/p')
host=$(echo "$body" | sed -n 's/.*host=\([^&]*\).*/\1/p' | sed 's/%\(..\)/\\x\1/g; s/+/ /g')
host=$(printf '%b' "$host")
if [ "$action" = "ping" ]; then
  echo "<pre>"
  sh -c "ping -c1 $host"
  echo "</pre>"
fi
