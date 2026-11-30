using System;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Mechanotransduction_Workbench_WinUI3.Services;

namespace Mechanotransduction_Workbench_WinUI3.ViewModels;

public partial class OverviewViewModel : ObservableObject
{
    private readonly ApiService _api;

    [ObservableProperty]
    private bool _isLoading;

    [ObservableProperty]
    private string _loadStatus = "Ready";

    [ObservableProperty]
    private string _totalPapers = "--";

    [ObservableProperty]
    private string _totalChains = "--";

    [ObservableProperty]
    private string _piezo1 = "--";

    [ObservableProperty]
    private string _trpv4 = "--";

    [ObservableProperty]
    private string _recentActivity = "No recent activity.";

    [ObservableProperty]
    private string _errorText = "";

    [ObservableProperty]
    private bool _errorVisible;

        [ObservableProperty]
        private bool _isConnected;

        [ObservableProperty]
        private string _connectionText = "Checking...";

        [ObservableProperty]
        private Microsoft.UI.Xaml.Media.SolidColorBrush _connectionForeground =
            new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.Gray);

    public OverviewViewModel(ApiService api)
    {
        _api = api;
    }

    [RelayCommand]
    public async Task LoadDataAsync()
    {
        if (IsLoading) return;
        IsLoading = true;
        try
        {
            LoadStatus = "Loading...";
            ErrorVisible = false;

            var stats = await _api.GetAsync<PaperStatsSummary>("/api/papers/stats/summary");
            TotalPapers = stats.TotalPapers.ToString();
            TotalChains = stats.TotalCausalChains.ToString();
            if (stats.ByChannel != null && stats.ByChannel.TryGetValue("PIEZO1", out var piezo1))
                Piezo1 = piezo1.ToString();
            if (stats.ByChannel != null && stats.ByChannel.TryGetValue("TRPV4", out var trpv4))
                Trpv4 = trpv4.ToString();

                IsConnected = true;
                ConnectionText = "Connected to server";
                ConnectionForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.LightGreen);

            LoadStatus = $"Last updated: {DateTime.Now:HH:mm:ss}";
            RecentActivity = $"Loaded {stats.TotalPapers} papers and {stats.TotalCausalChains} causal chains from server.";
        }
        catch (Exception ex)
        {
                IsConnected = false;
                ConnectionText = "Server not connected";
                ConnectionForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
            ErrorText = $"Error loading data: {ex.Message}";
            ErrorVisible = true;
            LoadStatus = "Error";
        }
        finally
        {
            IsLoading = false;
        }
    }

        [RelayCommand]
        public async Task TestConnectionAsync()
        {
            IsLoading = true;
            try
            {
                ConnectionText = "Checking connection...";
                ConnectionForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.Gray);

                var healthy = await _api.HealthCheckAsync();

                IsConnected = healthy;
                if (healthy)
                {
                    ConnectionText = "Connected to server";
                    ConnectionForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.LightGreen);
                    LoadStatus = "Connection verified";
                }
                else
                {
                    ConnectionText = "Server not connected";
                    ConnectionForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
                    LoadStatus = "Connection failed";
                }
            }
            catch (Exception ex)
            {
                IsConnected = false;
                ConnectionText = "Server not connected";
                ConnectionForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
                ErrorText = $"Connection error: {ex.Message}";
                ErrorVisible = true;
                LoadStatus = "Connection failed";
            }
            finally
            {
                IsLoading = false;
            }
        }
}
