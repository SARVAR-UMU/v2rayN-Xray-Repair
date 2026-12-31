using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Windows.Forms;

[assembly: AssemblyTitle("Xray Connection Diagnostics")]
[assembly: AssemblyDescription("Read-only connection diagnostics")]
[assembly: AssemblyProduct("Xray Connection Diagnostics")]
[assembly: AssemblyCompany("v2rayN-Xray-Repair")]
[assembly: AssemblyVersion("0.5.0.0")]
[assembly: AssemblyFileVersion("0.5.0.0")]

internal static class Launcher
{
    [STAThread]
    private static int Main(string[] args)
    {
        try
        {
            string root = AppDomain.CurrentDomain.BaseDirectory;
            string source = Path.Combine(root, "app", "app.py");
            bool smoke = args.Length == 1 && args[0] == "--smoke-test";
            bool startup = args.Length == 1 && args[0] == "--startup";
            bool enable = args.Length == 1 && args[0] == "--enable-autostart";
            bool disable = args.Length == 1 && args[0] == "--disable-autostart";
            if (args.Length != 0 && !(smoke || startup || enable || disable)) return 2;
            string interpreter = Path.Combine(root, "runtime",
                smoke || enable || disable ? "python.exe" : "pythonw.exe");
            if (!File.Exists(interpreter) || !File.Exists(source))
                throw new IOException("Missing application runtime.");
            string parameter = smoke ? " --smoke-test" : startup ? " --startup" :
                enable ? " --enable-autostart" : disable ? " --disable-autostart" : "";
            var info = new ProcessStartInfo
            {
                FileName = interpreter,
                Arguments = "-E -s -B \"" + source + "\"" + parameter,
                WorkingDirectory = Path.Combine(root, "app"),
                UseShellExecute = false,
                CreateNoWindow = true
            };
            using (Process child = Process.Start(info))
            {
                if (child == null) return 2;
                if (smoke || enable || disable)
                {
                    if (!child.WaitForExit(30000)) return 2;
                    return child.ExitCode;
                }
            }
            return 0;
        }
        catch (Exception)
        {
            MessageBox.Show("The application or its bundled runtime could not be started.",
                "Xray Connection Diagnostics", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 2;
        }
    }
}
