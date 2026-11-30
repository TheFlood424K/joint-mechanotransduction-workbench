using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Mechanotransduction.Workbench.Desktop.Services;

namespace Mechanotransduction.Workbench.Desktop.Views;

public partial class PipelinePanel : UserControl
{
    private readonly ApiService _api;
    private bool _isRunning;

    public PipelinePanel(ApiService api)
    {
        InitializeComponent();
        _api = api;
    }

    private async void BtnRunPipeline_Click(object sender, RoutedEventArgs e)
    {
        if (_isRunning) return;
        _isRunning = true;
        try
        {
            BtnRunPipeline.IsEnabled = false;
            BtnCollectPubMed.IsEnabled = false;
            TxtPipelineError.Visibility = Visibility.Collapsed;
            TxtPipelineStatus.Text = "Running pipeline...";

            // Call the sync pipeline endpoint
            var result = await _api.PostAsync<Dictionary<string, object>, PipelineResponse>(
                "/api/pipeline/run-sync",
                new Dictionary<string, object> { ["max_results"] = 20 });

            TxtPipelineStatus.Text = $"Pipeline completed. Papers: {result?.Stats.PapersFound ?? 0}, Chains: {result?.Stats.ChainsExtracted ?? 0}";
        }
        catch (Exception ex)
        {
            TxtPipelineError.Text = $"Pipeline error: {ex.Message}";
            TxtPipelineError.Visibility = Visibility.Visible;
            TxtPipelineStatus.Text = "Pipeline failed.";
        }
        finally
        {
            _isRunning = false;
            BtnRunPipeline.IsEnabled = true;
            BtnCollectPubMed.IsEnabled = true;
        }
    }

    private async void BtnCollectPubMed_Click(object sender, RoutedEventArgs e)
    {
        if (_isRunning) return;
        _isRunning = true;
        try
        {
            BtnRunPipeline.IsEnabled = false;
            BtnCollectPubMed.IsEnabled = false;
            TxtPipelineError.Visibility = Visibility.Collapsed;
            TxtPipelineStatus.Text = "Collecting from PubMed...";

            var result = await _api.PostAsync<Dictionary<string, object>, CollectionResponse>(
                "/api/papers/collect",
                new Dictionary<string, object> { ["queries"] = new List<string> { "PIEZO1 osteoarthritis", "TRPV4 cartilage" }, ["max_per_query"] = 15 });

            TxtPipelineStatus.Text = $"Collection completed. Papers: {result?.PapersCollected ?? 0}, Chains: {result?.ChainsExtracted ?? 0}";
        }
        catch (Exception ex)
        {
            TxtPipelineError.Text = $"Collection error: {ex.Message}";
            TxtPipelineError.Visibility = Visibility.Visible;
            TxtPipelineStatus.Text = "Collection failed.";
        }
        finally
        {
            _isRunning = false;
            BtnRunPipeline.IsEnabled = true;
            BtnCollectPubMed.IsEnabled = true;
        }
    }
}
