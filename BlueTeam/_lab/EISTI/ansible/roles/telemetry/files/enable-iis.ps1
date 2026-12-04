Set-WebConfigurationProperty -pspath 'MACHINE/WEBROOT/APPHOST' \
-filter "system.applicationHost/sites/siteDefaults/logFile" \
-name "logFormat" -value "W3C"