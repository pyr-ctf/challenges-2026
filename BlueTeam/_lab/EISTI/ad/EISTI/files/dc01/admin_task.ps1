# connect to FILESERVER as DA and run whoami
$Username = "EISTI\christophe"
$Password = "intercecyteg1604892008"
$SecurePassword = ConvertTo-SecureString $Password -AsPlainText -Force
$Credential = New-Object System.Management.Automation.PSCredential($Username, $SecurePassword)
Invoke-Command -ComputerName "FILESERVER" -Credential $Credential -ScriptBlock {
    cmd.exe /c whoami > C:\Windows\Temp\admin_task.txt
}