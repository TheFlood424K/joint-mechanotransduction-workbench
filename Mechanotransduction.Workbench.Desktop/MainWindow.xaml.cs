using System;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Mechanotransduction.Workbench.Desktop.Services;
using Mechanotransduction.Workbench.Desktop.Views;

namespace Mechanotransduction.Workbench.Desktop;

public partial class MainWindow : Window
{
    private readonly ApiService _api = new();
    private string _currentView = "overview";
    private SettingsWindow? _settingsWindow;
    private OverviewPanel? _overviewPanel;
    private PipelinePanel? _pipelinePanel;
    private SearchPanel? _searchPanel;
    private TracerPanel? _tracerPanel;
    private SynthesisPanel? _synthesisPanel;

    public MainWindow()
    {
        InitializeComponent();
        _ = InitializeAsync();
    }

    private async Task InitializeAsync()
    {
        TxtCurrentDate.Text = DateTime.Now.ToString("dddd, MMMM d, yyyy");
        await CheckServerStatusAsync();
        NavigateToView("overview");
        _ = PeriodicStatusCheckAsync();
    }

    private async Task CheckServerStatusAsync()
    {
        try
        {
            var healthy = await _api.HealthCheckAsync();
            if (healthy)
            {
                TxtStatusBadge.Text = "● Connected";
                TxtStatusBadge.Foreground = System.Windows.Media.Brushes.Green;
                TxtServerOffline.Visibility = System.Windows.Visibility.Collapsed;
                ContentHost.Visibility = System.Windows.Visibility.Visible;
            }
            else
            {
                TxtStatusBadge.Text = "● Offline";
                TxtStatusBadge.Foreground = System.Windows.Media.Brushes.OrangeRed;
                TxtServerOffline.Visibility = System.Windows.Visibility.Visible;
                ContentHost.Visibility = System.Windows.Visibility.Collapsed;
            }
        }
        catch
        {
            TxtStatusBadge.Text = "● Offline";
            TxtStatusBadge.Foreground = System.Windows.Media.Brushes.OrangeRed;
            TxtServerOffline.Visibility = System.Windows.Visibility.Visible;
            ContentHost.Visibility = System.Windows.Visibility.Collapsed;
        }
    }

    private async Task PeriodicStatusCheckAsync()
    {
        while (true)
        {
            await Task.Delay(TimeSpan.FromSeconds(30));
            await CheckServerStatusAsync();
        }
    }

    private void NavButton_Click(object sender, RoutedEventArgs e)
    {
        if (sender is Button btn && btn.Tag is string tag)
        {
            NavigateToView(tag);
        }
    }

    private void NavigateToView(string viewName)
    {
        _currentView = viewName;
        TxtCurrentView.Text = viewName switch
        {
            "overview" => "Timeline &amp; Progress",
            "pipeline" => "Phase I: Literature Tools",
            "search" => "Phase II: Expression Matrix",
            "tracer" => "Phase III: Kinetic Simulator",
            "synthesis" => "Phase IV: Manuscript Hub",
            "settings" => "Settings",
            _ => viewName
        };

        UpdateNavButtonStates(viewName);

        if (viewName == "settings")
        {
            OpenSettings();
        }
        else
        {
            ContentHost.Content = viewName switch
            {
                "overview" => _overviewPanel ??= new OverviewPanel(_api),
                "pipeline" => _pipelinePanel ??= new PipelinePanel(_api),
                "search" => _searchPanel ??= new SearchPanel(_api),
                "tracer" => _tracerPanel ??= new TracerPanel(_api),
                "synthesis" => _synthesisPanel ??= new SynthesisPanel(_api),
                _ => _overviewPanel ??= new OverviewPanel(_api)
            };
        }
    }

    private void UpdateNavButtonStates(string activeView)
    {
        foreach (var btn in new[] { BtnOverview, BtnPipeline, BtnSearch, BtnTracer, BtnSynthesis, BtnSettings })
        {
            if (btn != null)
            {
                btn.SetValue(Button.IsDefaultProperty, btn.Tag?.ToString() == activeView);
            }
        }
    }

    private void OpenSettings()
    {
        if (_settingsWindow == null || !_settingsWindow.IsLoaded)
        {
            _settingsWindow = new SettingsWindow();
            _settingsWindow.Owner = this;
        }
        _settingsWindow.Show();
        _settingsWindow.Activate();
    }

    protected override void OnClosed(EventArgs e)
    {
        _settingsWindow?.Close();
        base.OnClosed(e);
    }
}