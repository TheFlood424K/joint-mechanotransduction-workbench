using System.IO;
using System.Text.Json;
using System.Windows;

namespace Mechanotransduction.Workbench.Desktop.Views;

public partial class SettingsWindow : Window
{
    private const string SettingsFile = "settings.json";

    public class AppSettings
    {
        public string EndpointUrl { get; set; } = "http://127.0.0.1:50191/v1";
        public string ModelId { get; set; } = "qwen2.5-1.5b-instruct-qnn-npu";
        public string ApiKey { get; set; } = string.Empty;
        public bool EnableAI { get; set; } = true;
        public string Theme { get; set; } = "Dark";
        public bool AutoConnect { get; set; } = true;
        public string DatabasePath { get; set; } = "./data/mechanotransduction.db";
        public string VectorDbPath { get; set; } = "./data/vectors.db";
    }

    private AppSettings _settings = new();

    public SettingsWindow()
    {
        InitializeComponent();
        LoadSettings();
    }

    private void LoadSettings()
    {
        try
        {
            if (File.Exists(SettingsFile))
            {
                var json = File.ReadAllText(SettingsFile);
                _settings = JsonSerializer.Deserialize<AppSettings>(json) ?? new AppSettings();
            }
        }
        catch
        {
            _settings = new AppSettings();
        }

        TxtEndpointUrl.Text = _settings.EndpointUrl;
        TxtModelId.Text = _settings.ModelId;
        TxtApiKey.Text = _settings.ApiKey;
        ChkEnableAI.IsChecked = _settings.EnableAI;
        CmbTheme.SelectedIndex = _settings.Theme == "Light" ? 1 : 0;
        ChkAutoConnect.IsChecked = _settings.AutoConnect;
        TxtDbPath.Text = _settings.DatabasePath;
        TxtVectorDbPath.Text = _settings.VectorDbPath;
    }

    private void SaveSettings()
    {
        _settings.EndpointUrl = TxtEndpointUrl.Text.Trim();
        _settings.ModelId = TxtModelId.Text.Trim();
        _settings.ApiKey = TxtApiKey.Text.Trim();
        _settings.EnableAI = ChkEnableAI.IsChecked ?? true;
        _settings.Theme = CmbTheme.SelectedIndex == 1 ? "Light" : "Dark";
        _settings.AutoConnect = ChkAutoConnect.IsChecked ?? true;
        _settings.DatabasePath = TxtDbPath.Text.Trim();
        _settings.VectorDbPath = TxtVectorDbPath.Text.Trim();

        try
        {
            var json = JsonSerializer.Serialize(_settings, new JsonSerializerOptions { WriteIndented = true });
            File.WriteAllText(SettingsFile, json);
        }
        catch (Exception ex)
        {
            MessageBox.Show($"Failed to save settings: {ex.Message}", "Error",
                MessageBoxButton.OK, MessageBoxImage.Error);
        }
    }

    private void Save_Click(object sender, RoutedEventArgs e)
    {
        SaveSettings();
        App.ApplyTheme(_settings.Theme);
        Close();
    }

    private void Cancel_Click(object sender, RoutedEventArgs e)
    {
        Close();
    }
}