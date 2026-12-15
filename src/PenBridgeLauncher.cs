using System;
using System.Collections.Generic;
using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Security.Cryptography;
using System.Reflection;
using System.Windows.Forms;
using System.Threading;

[assembly: AssemblyTitle("PenBridge")]
[assembly: AssemblyProduct("PenBridge")]
[assembly: AssemblyVersion("1.0.0.0")]
[assembly: AssemblyFileVersion("1.0.0.0")]

namespace PenBridge.Desktop
{
    /// <summary>
    /// Przygotowuje pliki PenBridge i uruchamia okno aplikacji.
    /// </summary>
    internal static class Launcher
    {
        private const string ApplicationName = "PenBridge";
        private const string CacheFolder = "app";
        private const string EmbeddedPackage = "PenBridge.payload.zip";
        private const string LauncherArguments = "-NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File ";
        private const string PowerShellPath = @"WindowsPowerShell\v1.0\powershell.exe";
        private const string ScriptPath = @"src\PenBridge.ps1";

        [STAThread]
        private static int Main()
        {
            try
            {
                string applicationPath = ResolveApplicationPath();
                string scriptPath = Path.Combine(applicationPath, ScriptPath);

                if (!File.Exists(scriptPath))
                {
                    return ShowFailure("Brakuje plików PenBridge. Pobierz ponownie aplikację.");
                }

                return StartApplication(applicationPath, scriptPath);
            }
            catch (Win32Exception error)
            {
                return ShowFailure("Nie udało się otworzyć okna PenBridge. " + error.Message);
            }
            catch (IOException error)
            {
                return ShowFailure("Nie udało się przygotować plików PenBridge. " + error.Message);
            }
            catch (UnauthorizedAccessException error)
            {
                return ShowFailure("Brak dostępu do plików PenBridge. " + error.Message);
            }
            catch (InvalidDataException error)
            {
                return ShowFailure("Pakiet PenBridge jest uszkodzony. " + error.Message);
            }
        }

        private static string ResolveApplicationPath()
        {
            using (Stream package = Assembly.GetExecutingAssembly().GetManifestResourceStream(EmbeddedPackage))
            {
                if (package == null)
                {
                    return AppDomain.CurrentDomain.BaseDirectory;
                }

                string fingerprint;

                using (SHA256 hash = SHA256.Create())
                {
                    fingerprint = BitConverter.ToString(hash.ComputeHash(package)).Replace("-", "");
                }

                string localData = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                string cache = Path.Combine(localData, ApplicationName, CacheFolder);
                string destination = Path.Combine(cache, fingerprint);

                string mutexName = @"Local\PenBridgeCache-" + fingerprint;

                using (Mutex mutex = new Mutex(false, mutexName))
                {
                    bool entered = false;

                    try
                    {
                        try
                        {
                            entered = mutex.WaitOne(TimeSpan.FromSeconds(20));
                        }
                        catch (AbandonedMutexException)
                        {
                            entered = true;
                        }

                        if (!entered)
                        {
                            throw new IOException("Przekroczono czas przygotowania plików PenBridge.");
                        }

                        package.Position = 0;
                        if (Directory.Exists(destination))
                        {
                            if (CacheMatches(package, destination))
                            {
                                return destination;
                            }

                            // Niespójnych plików nie uruchamiamy ani nie nadpisujemy w miejscu.
                            Directory.Move(destination, Path.Combine(cache, "invalid-" + Guid.NewGuid().ToString("N")));
                        }

                        string staging = Path.Combine(cache, Guid.NewGuid().ToString("N"));
                        Directory.CreateDirectory(staging);

                        try
                        {
                            package.Position = 0;
                            ExtractPackage(package, staging);
                            Directory.Move(staging, destination);
                        }
                        finally
                        {
                            if (Directory.Exists(staging))
                            {
                                Directory.Delete(staging, true);
                            }
                        }

                        return destination;
                    }
                    finally
                    {
                        if (entered)
                        {
                            mutex.ReleaseMutex();
                        }
                    }
                }
            }
        }

        private static bool CacheMatches(Stream package, string destination)
        {
            if ((File.GetAttributes(destination) & FileAttributes.ReparsePoint) != 0)
            {
                return false;
            }

            string root = Path.GetFullPath(destination) + Path.DirectorySeparatorChar;
            HashSet<string> files = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            Stack<string> directories = new Stack<string>();
            directories.Push(destination);

            while (directories.Count > 0)
            {
                foreach (string item in Directory.EnumerateFileSystemEntries(directories.Pop()))
                {
                    FileAttributes attributes = File.GetAttributes(item);
                    if ((attributes & FileAttributes.ReparsePoint) != 0)
                    {
                        return false;
                    }

                    if ((attributes & FileAttributes.Directory) != 0)
                    {
                        directories.Push(item);
                    }
                    else
                    {
                        files.Add(item);
                    }
                }
            }

            using (ZipArchive archive = new ZipArchive(package, ZipArchiveMode.Read, leaveOpen: true))
            using (SHA256 hash = SHA256.Create())
            {
                foreach (ZipArchiveEntry entry in archive.Entries)
                {
                    string output = PackageEntryPath(root, entry);
                    if (!files.Remove(output) || new FileInfo(output).Length != entry.Length)
                    {
                        return false;
                    }

                    using (Stream expected = entry.Open())
                    using (Stream actual = File.OpenRead(output))
                    {
                        if (BitConverter.ToString(hash.ComputeHash(expected)) != BitConverter.ToString(hash.ComputeHash(actual)))
                        {
                            return false;
                        }
                    }
                }
            }

            return files.Count == 0;
        }

        private static string PackageEntryPath(string root, ZipArchiveEntry entry)
        {
            string output = Path.GetFullPath(Path.Combine(root, entry.FullName));
            if (!output.StartsWith(root, StringComparison.OrdinalIgnoreCase) || entry.Name.Length == 0)
            {
                throw new InvalidDataException("Nieprawidłowa ścieżka w pakiecie.");
            }

            return output;
        }

        private static void ExtractPackage(Stream package, string destination)
        {
            string root = Path.GetFullPath(destination) + Path.DirectorySeparatorChar;

            using (ZipArchive archive = new ZipArchive(package, ZipArchiveMode.Read, leaveOpen: true))
            {
                foreach (ZipArchiveEntry entry in archive.Entries)
                {
                    string output = PackageEntryPath(root, entry);

                    Directory.CreateDirectory(Path.GetDirectoryName(output));

                    using (Stream input = entry.Open())
                    using (FileStream file = new FileStream(output, FileMode.CreateNew, FileAccess.Write))
                    {
                        input.CopyTo(file);
                    }
                }
            }
        }

        private static int StartApplication(string applicationPath, string scriptPath)
        {
            ProcessStartInfo startInfo = new ProcessStartInfo
            {
                FileName = Path.Combine(Environment.SystemDirectory, PowerShellPath),
                Arguments = LauncherArguments + "\"" + scriptPath + "\"",
                WorkingDirectory = applicationPath,
                UseShellExecute = false,
                CreateNoWindow = true,
                WindowStyle = ProcessWindowStyle.Hidden
            };

            using (Process launcher = Process.Start(startInfo))
            {
                return launcher == null ? ShowFailure("Nie udało się otworzyć okna PenBridge.") : 0;
            }
        }

        private static int ShowFailure(string message)
        {
            MessageBox.Show(message, ApplicationName, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
