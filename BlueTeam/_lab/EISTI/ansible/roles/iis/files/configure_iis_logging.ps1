Import-Module WebAdministration

# Appliquer sur tous les sites IIS
$sites = Get-ChildItem IIS:\Sites

foreach ($site in $sites) {

    $siteName = $site.Name

    Write-Host "Configuring logging for $siteName"

    # Activer le logging
    Set-ItemProperty "IIS:\Sites\$siteName" -Name logFile.enabled -Value True

    # Format W3C
    Set-ItemProperty "IIS:\Sites\$siteName" -Name logFile.logFormat -Value "W3C"

    # Dossier de logs
    Set-ItemProperty "IIS:\Sites\$siteName" -Name logFile.directory -Value "C:\inetpub\logs\LogFiles"

    # Rotation quotidienne
    Set-ItemProperty "IIS:\Sites\$siteName" -Name logFile.period -Value "Daily"

    # Champs à logger : exactement le layout que le pipeline Elastic de l'intégration IIS sait
    # parser AVEC sc-bytes (grok positionnel ; s-port et sc-substatus y sont obligatoires) :
    # date time s-ip cs-method cs-uri-stem cs-uri-query s-port cs-username c-ip cs(User-Agent)
    # cs(Referer) sc-status sc-substatus sc-win32-status sc-bytes cs-bytes time-taken.
    # Ajouter/retirer un champ casse le parsing (error.message dans Kibana) : ne pas toucher.
    # BytesSent = http.response.body.bytes : distingue les .env vides de la vraie fuite (Q4).
    $logFlags = "Date,Time,ServerIP,Method,UriStem,UriQuery,HttpStatus,Win32Status,BytesSent,BytesRecv,TimeTaken,ServerPort,UserName,ClientIP,UserAgent,Referer,HttpSubStatus"

    Set-ItemProperty "IIS:\Sites\$siteName" -Name logFile.logExtFileFlags -Value $logFlags
}

# Activer Failed Request Tracing (optionnel)
Set-WebConfigurationProperty -pspath 'MACHINE/WEBROOT/APPHOST' `
-filter "system.applicationHost/sites/siteDefaults/traceFailedRequestsLogging" `
-name "enabled" -value "True"

Write-Host "IIS logging configured successfully"
