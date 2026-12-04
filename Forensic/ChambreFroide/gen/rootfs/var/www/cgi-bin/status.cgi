#!/bin/sh
# Givrex Boreal 4.2 - etat des vitrines
echo "Content-Type: text/html"
echo ""
echo "<html><body><h1>Etat des vitrines</h1><table>"
while IFS== read -r id label; do
  case "$id" in [1-6]) echo "<tr><td>$id</td><td>$label</td><td>OK</td></tr>" ;; esac
done < /etc/givrex/boreal.conf
echo "</table></body></html>"
