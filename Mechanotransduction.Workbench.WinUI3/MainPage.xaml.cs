using Microsoft.UI.Xaml.Controls;
using Mechanotransduction_Workbench_WinUI3.Services;
using Mechanotransduction_Workbench_WinUI3.ViewModels;
using Mechanotransduction_Workbench_WinUI3.Views;

namespace Mechanotransduction_Workbench_WinUI3;

public sealed partial class MainPage : Page
{
    private readonly ApiService _api;

    private readonly OverviewViewModel _overviewVm;
    private readonly PipelineViewModel _pipelineVm;
    private readonly SearchViewModel _searchVm;
    private readonly TracerViewModel _tracerVm;
    private readonly SynthesisViewModel _synthesisVm;

    private readonly OverviewView _overviewView;
    private readonly PipelineView _pipelineView;
    private readonly SearchView _searchView;
    private readonly TracerView _tracerView;
    private readonly SynthesisView _synthesisView;
    private readonly SettingsView _settingsView;

    public MainPage()
    {
            Console.WriteLine("[MAINPAGE] Constructor started");
            try
            {
                this.InitializeComponent();
                Console.WriteLine("[MAINPAGE] InitializeComponent succeeded");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[MAINPAGE] InitializeComponent FAILED: {ex.Message}");
                Console.WriteLine($"[MAINPAGE] Stack: {ex.StackTrace}");
                throw;
            }

            try
            {
                _api = new ApiService();
                Console.WriteLine("[MAINPAGE] ApiService created");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[MAINPAGE] ApiService FAILED: {ex.Message}");
                Console.WriteLine($"[MAINPAGE] Stack: {ex.StackTrace}");
                throw;
            }

            try
            {
                _overviewVm = new OverviewViewModel(_api);
                Console.WriteLine("[MAINPAGE] OverviewViewModel created");
                _pipelineVm = new PipelineViewModel(_api);
                Console.WriteLine("[MAINPAGE] PipelineViewModel created");
                _searchVm = new SearchViewModel(_api);
                Console.WriteLine("[MAINPAGE] SearchViewModel created");
                _tracerVm = new TracerViewModel(_api);
                Console.WriteLine("[MAINPAGE] TracerViewModel created");
                _synthesisVm = new SynthesisViewModel(_api);
                Console.WriteLine("[MAINPAGE] SynthesisViewModel created");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[MAINPAGE] ViewModel creation FAILED: {ex.Message}");
                Console.WriteLine($"[MAINPAGE] Stack: {ex.StackTrace}");
                throw;
            }

            try
            {
                _overviewView = new OverviewView(_overviewVm);
                Console.WriteLine("[MAINPAGE] OverviewView created");
                _pipelineView = new PipelineView(_pipelineVm);
                Console.WriteLine("[MAINPAGE] PipelineView created");
                _searchView = new SearchView(_searchVm);
                Console.WriteLine("[MAINPAGE] SearchView created");
                _tracerView = new TracerView(_tracerVm);
                Console.WriteLine("[MAINPAGE] TracerView created");
                _synthesisView = new SynthesisView(_synthesisVm);
                Console.WriteLine("[MAINPAGE] SynthesisView created");
                _settingsView = new SettingsView(new SettingsViewModel(_api));
                Console.WriteLine("[MAINPAGE] SettingsView created");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[MAINPAGE] View creation FAILED: {ex.Message}");
                Console.WriteLine($"[MAINPAGE] Stack: {ex.StackTrace}");
                throw;
            }

            try
            {
                NavView.SelectedItem = OverviewItem;
                Console.WriteLine("[MAINPAGE] SelectedItem set");
                ContentControl.Content = _overviewView;
                Console.WriteLine("[MAINPAGE] ContentControl.Content set");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[MAINPAGE] Initial navigation FAILED: {ex.Message}");
                Console.WriteLine($"[MAINPAGE] Stack: {ex.StackTrace}");
                throw;
            }

            try
            {
                _ = _overviewVm.LoadDataAsync();
                Console.WriteLine("[MAINPAGE] LoadDataAsync called");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"[MAINPAGE] LoadDataAsync FAILED: {ex.Message}");
                Console.WriteLine($"[MAINPAGE] Stack: {ex.StackTrace}");
            }

            Console.WriteLine("[MAINPAGE] Constructor completed");
    }

    private void NavView_SelectionChanged(Microsoft.UI.Xaml.Controls.NavigationView sender, Microsoft.UI.Xaml.Controls.NavigationViewSelectionChangedEventArgs args)
    {
        if (args.SelectedItemContainer == null) return;

        var tag = args.SelectedItemContainer.Tag?.ToString();

        ContentControl.Content = tag switch
        {
            "Overview" => _overviewView,
            "Pipeline" => _pipelineView,
            "Search" => _searchView,
            "Tracer" => _tracerView,
            "Synthesis" => _synthesisView,
            "Settings" => _settingsView,
            _ => _overviewView
        };
    }
}
