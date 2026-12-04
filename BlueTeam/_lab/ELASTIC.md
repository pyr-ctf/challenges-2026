# Elastic - Post Install setup

Once fleet is having default ludus policy 

-> Policy used by default on agents : "Ludus-Agent-Policy"

## IIS Inte

- Add IIS Integrations:
  - name: iis-eisti
  - config: default
  - hosts: 

API request todo :

```json
POST kbn:/api/fleet/package_policies
{
  "policy_ids": [
    "491856db-eafa-4fc5-8b6a-70e11c6be428"
  ],
  "package": {
    "name": "iis",
    "version": "1.24.5"
  },
  "name": "iis-eisti",
  "description": "",
  "namespace": "",
  "inputs": {
    "iis-logfile": {
      "enabled": true,
      "vars": {},
      "streams": {
        "iis.access": {
          "enabled": true,
          "vars": {
            "paths": [
              "C:/inetpub/logs/LogFiles/*/*.log"
            ],
            "tags": [
              "iis-access"
            ],
            "preserve_original_event": false,
            "ignore_older": "72h"
          }
        },
        "iis.error": {
          "enabled": true,
          "vars": {
            "paths": [
              "C:/Windows/System32/LogFiles/HTTPERR/*.log"
            ],
            "tags": [
              "iis-error"
            ],
            "preserve_original_event": false,
            "ignore_older": "72h"
          }
        }
      }
    },
    "iis-iis/metrics": {
      "enabled": true,
      "vars": {
        "period": "10s"
      },
      "streams": {
        "iis.application_pool": {
          "enabled": true,
          "vars": {
            "name": []
          }
        },
        "iis.webserver": {
          "enabled": true,
          "vars": {}
        },
        "iis.website": {
          "enabled": true,
          "vars": {}
        }
      }
    }
  }
}
```

