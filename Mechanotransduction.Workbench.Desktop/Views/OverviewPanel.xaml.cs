using System;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Mechanotransduction.Workbench.Desktop.Services;

namespace Mechanotransduction.Workbench.Desktop.Views;

public partial class OverviewPanel : UserControl
{
    private readonly ApiService _api;
    private bool _isLoading;

    public OverviewPanel(ApiService api)
    {
        InitializeComponent();
        _api = api;
        _ = LoadDataAsync();
    }

    private async Task LoadDataAsync()
    {
        if (_isLoading) return;
        _isLoading = true;
        try
        {
            TxtLoadStatus.Text = "Loading...";
            TxtError.Visibility = Visibility.Collapsed;

            var stats = await _api.GetAsync<PaperStatsSummary>("/api/papers/stats/summary");
            TxtTotalPapers.Text = stats.TotalPapers.ToString();
            TxtTotalChains.Text = stats.TotalCausalChains.ToString();
            if (stats.ByChannel != null && stats.ByChannel.TryGetValue("PIEZO1", out var piezo1))
                TxtPiezo1.Text = piezo1.ToString();
            if (stats.ByChannel != null && stats.ByChannel.TryGetValue("TRPV4", out var trpv4))
                TxtTrpv4.Text = trpv4.ToString();

            TxtLoadStatus.Text = $"Last updated: {DateTime.Now:HH:mm:ss}";
            TxtRecentActivity.Text = $"Loaded {stats.TotalPapers} papers and {stats.TotalCausalChains} causal chains from server.";
        }
        catch (Exception ex)
        {
            TxtError.Text = $"Error loading data: {ex.Message}";
            TxtError.Visibility = Visibility.Visible;
            TxtLoadStatus.Text = "Error";
        }
        finally
        {
            _isLoading = false;
        }
    }

    private async void RefreshButton_Click(object sender, RoutedEventArgs e)
    {
        await LoadDataAsync();
    }
}
