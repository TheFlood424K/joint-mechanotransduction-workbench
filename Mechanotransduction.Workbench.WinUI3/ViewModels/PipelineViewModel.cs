using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Mechanotransduction_Workbench_WinUI3.Services;

namespace Mechanotransduction_Workbench_WinUI3.ViewModels;

public partial class PipelineViewModel : ObservableObject
{
    private readonly ApiService _api;

    [ObservableProperty]
    private bool _isRunning;

    [ObservableProperty]
    private string _statusText = "No active jobs";

    [ObservableProperty]
    private string _errorText = "";

    [ObservableProperty]
    private bool _errorVisible;

        [ObservableProperty]
        private int _progressValue;

        [ObservableProperty]
        private string _progressText = "";

    public PipelineViewModel(ApiService api)
    {
        _api = api;
    }

    [RelayCommand]
    public async Task RunPipelineAsync()
    {
        if (IsRunning) return;
        IsRunning = true;
        try
        {
            ErrorVisible = false;
                ProgressValue = 0;
                ProgressText = "Starting pipeline...";
            StatusText = "Running pipeline...";

                // Simulate progress stages
                ProgressValue = 25;
                ProgressText = "Fetching papers...";
                await Task.Delay(500);

            var result = await _api.PostAsync<Dictionary<string, object>, PipelineResponse>(
                "/api/pipeline/run-sync",
                new Dictionary<string, object> { ["max_results"] = 20 });

                ProgressValue = 100;
                ProgressText = "Complete";
            StatusText = $"Pipeline completed. Papers: {result?.Stats.PapersFound ?? 0}, Chains: {result?.Stats.ChainsExtracted ?? 0}";
        }
        catch (Exception ex)
        {
                ProgressValue = 0;
                ProgressText = "Failed";
            ErrorText = $"Pipeline error: {ex.Message}";
            ErrorVisible = true;
            StatusText = "Pipeline failed.";
        }
        finally
        {
            IsRunning = false;
        }
    }

    [RelayCommand]
    public async Task CollectFromPubMedAsync()
    {
        if (IsRunning) return;
        IsRunning = true;
        try
        {
            ErrorVisible = false;
                ProgressValue = 0;
                ProgressText = "Starting collection...";
            StatusText = "Collecting from PubMed...";

                ProgressValue = 30;
                ProgressText = "Searching PubMed...";
                await Task.Delay(500);

            var result = await _api.PostAsync<Dictionary<string, object>, CollectionResponse>(
                "/api/papers/collect",
                new Dictionary<string, object>
                {
                    ["queries"] = new List<string> { "PIEZO1 osteoarthritis", "TRPV4 cartilage" },
                    ["max_per_query"] = 15
                });

                ProgressValue = 100;
                ProgressText = "Complete";
            StatusText = $"Collection completed. Papers: {result?.PapersCollected ?? 0}, Chains: {result?.ChainsExtracted ?? 0}";
        }
        catch (Exception ex)
        {
                ProgressValue = 0;
                ProgressText = "Failed";
            ErrorText = $"Collection error: {ex.Message}";
            ErrorVisible = true;
            StatusText = "Collection failed.";
        }
        finally
        {
            IsRunning = false;
        }
    }
}
