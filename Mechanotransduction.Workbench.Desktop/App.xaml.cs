using System.IO;
using System.Text.Json;
using System.Windows;

namespace Mechanotransduction.Workbench.Desktop;

public partial class App : Application
{
    private static readonly Uri LightColorsUri = new(
        "pack://application:,,,/Mechanotransduction.Workbench.Desktop;component/Styles/FluentColorsLight.xaml",
        UriKind.Absolute);

    private static ResourceDictionary? _lightColors;

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        ApplyTheme(LoadThemePreference());
    }

    /// <summary>
    /// Applies a color theme ("Dark" or "Light") to the whole app.
    /// The light palette (Styles/FluentColorsLight.xaml) overrides the
    /// FluentColor-* values of the default dark dictionary; every
    /// FluentBrush-* alias resolves its Color through DynamicResource,
    /// so adding or removing that one merged dictionary re-themes
    /// every window without touching the views.
    /// </summary>
    public static void ApplyTheme(string theme)
    {
        var dictionaries = Application.Current.Resources.MergedDictionaries;
        if (theme == "Light")
        {
            if (_lightColors == null)
            {
                _lightColors = new ResourceDictionary { Source = LightColorsUri };
                dictionaries.Add(_lightColors);
            }
        }
        else if (_lightColors != null)
        {
            dictionaries.Remove(_lightColors);
            _lightColors = null;
        }
    }

    private static string LoadThemePreference()
    {
        try
        {
            const string settingsFile = "settings.json";
            if (File.Exists(settingsFile))
            {
                using var doc = JsonDocument.Parse(File.ReadAllText(settingsFile));
                if (doc.RootElement.TryGetProperty("Theme", out var theme))
                {
                    return theme.GetString() ?? "Dark";
                }
            }
        }
        catch
        {
            // Unreadable settings fall through to the dark default.
        }
        return "Dark";
    }
}
