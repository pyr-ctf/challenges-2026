<%@ WebHandler Language="C#" Class="UploadHandler" %>

using System;
using System.IO;
using System.Web;

public class UploadHandler : IHttpHandler
{
    public void ProcessRequest(HttpContext context)
    {
        context.Response.ContentType = "application/json";

        if (context.Request.Files.Count == 0)
        {
            context.Response.Write("{\"error\":\"no file\"}");
            return;
        }

        HttpPostedFile file = context.Request.Files[0];

        string folder = context.Server.MapPath("~/uploads/");

        if (!Directory.Exists(folder))
        {
            Directory.CreateDirectory(folder);
        }

        string fileName = Guid.NewGuid().ToString() + "_" + Path.GetFileName(file.FileName);

        string path = Path.Combine(folder, fileName);

        file.SaveAs(path);

        context.Response.Write("{\"ok\":true,\"file\":\"" + fileName + "\"}");
    }

    public bool IsReusable
    {
        get { return false; }
    }
}