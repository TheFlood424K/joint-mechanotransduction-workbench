using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Data;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Navigation;
using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

// To learn more about WinUI, the WinUI project structure,
// and more about our project templates, see: http://aka.ms/winui-project-info.

namespace Mechanotransduction_Workbench_WinUI3;

/// <summary>
/// Provides application-specific behavior to supplement the default Application class.
/// </summary>
public partial class App : Application
{
    /// <summary>
    /// The main application window. Use <c>App.Window</c> from any class that needs
    /// the window reference (for dialogs, pickers, interop, etc.).
    /// </summary>
    public static Window Window { get; private set; } = null!;

    /// <summary>
    /// The UI thread dispatcher. Use <c>App.DispatcherQueue</c> to marshal calls
    /// to the UI thread. Fully qualified to avoid CS0104 ambiguity with
    /// <see cref="Windows.System.DispatcherQueue"/>.
    /// </summary>
    public static Microsoft.UI.Dispatching.DispatcherQueue DispatcherQueue { get; private set; } = null!;

    /// <summary>
    /// The native window handle (HWND). Use for file pickers,
    /// <c>DataTransferManager</c>, and any WinRT interop that requires
    /// <c>InitializeWithWindow</c>.
    /// </summary>
    public static nint WindowHandle =>
        WinRT.Interop.WindowNative.GetWindowHandle(Window);

        /// <summary>
        /// Path to the crash log file on the Desktop.
        /// </summary>
        private static readonly string CrashLogPath =
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Desktop), "mechano-crash.log");

    /// <summary>
    /// Initializes the singleton application object.
    /// </summary>
    public App()
    {
            Console.WriteLine("[APP] Constructor started");
            try
            {
                InitializeComponent();
                Console.WriteLine("[APP] InitializeComponent succeeded");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[APP] InitializeComponent FAILED: {ex.Message}");
                Console.WriteLine($"[APP] Stack: {ex.StackTrace}");
                    WriteCrashLog(ex, "InitializeComponent");
                throw;
            }
        UnhandledException += App_UnhandledException;

            // Additional .NET exception handler for exceptions that bypass the XAML handler.
            AppDomain.CurrentDomain.UnhandledException += CurrentDomain_UnhandledException;
            Console.WriteLine("[APP] Constructor completed");
    }

    private static void App_UnhandledException(object sender, Microsoft.UI.Xaml.UnhandledExceptionEventArgs e)
    {
        try
        {
                WriteCrashLog(e.Exception, "XAML UnhandledException");
            }
            catch { }
        }

        private static void CurrentDomain_UnhandledException(object sender, System.UnhandledExceptionEventArgs e)
        {
            try
            {
                var ex = e.ExceptionObject as Exception;
                WriteCrashLog(ex, "AppDomain UnhandledException");
            }
            catch { }
        }

        private static void WriteCrashLog(Exception? ex, string? context = null)
        {
            try
            {
                var sb = new StringBuilder();
                sb.AppendLine($"{DateTime.Now:yyyy-MM-dd HH:mm:ss.fff}");
                if (!string.IsNullOrEmpty(context))
                    sb.AppendLine($"Context: {context}");
                if (ex != null)
                {
                    sb.AppendLine($"Message: {ex.Message}");
                    sb.AppendLine($"Type: {ex.GetType().FullName}");
                    sb.AppendLine($"StackTrace: {ex.StackTrace}");
                }
                sb.AppendLine();
                File.AppendAllText(CrashLogPath, sb.ToString());
        }
        catch { }
    }

    /// <summary>
    /// Invoked when the application is launched.
    /// </summary>
    /// <param name="args">Details about the launch request and process.</param>
    protected override void OnLaunched(Microsoft.UI.Xaml.LaunchActivatedEventArgs args)
    {
            Console.WriteLine("[APP] OnLaunched started");
        try
        {
            Window = new MainWindow();
                Console.WriteLine("[APP] MainWindow created");
            DispatcherQueue = Microsoft.UI.Dispatching.DispatcherQueue.GetForCurrentThread();
                Console.WriteLine("[APP] DispatcherQueue obtained");
            Window.Activate();
                Console.WriteLine("[APP] Window.Activate called");
        }
        catch (Exception ex)
        {
                Console.WriteLine($"[APP] OnLaunched FAILED: {ex.Message}");
                Console.WriteLine($"[APP] Stack: {ex.StackTrace}");
                    WriteCrashLog(ex, "OnLaunched");
            throw;
        }
    }
}
