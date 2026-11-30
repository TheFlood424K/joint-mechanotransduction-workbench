using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Mechanotransduction_Workbench_WinUI3.Services;

namespace Mechanotransduction_Workbench_WinUI3.ViewModels;

public partial class SynthesisViewModel : ObservableObject
{
    private readonly ApiService _api;

    [ObservableProperty]
    private bool _isProcessing;

    [ObservableProperty]
    private string _channel = "PIEZO1";

    [ObservableProperty]
    private string _cytokine = "IL-6";

        /// <summary>
        /// Available channel options for the synthesis ComboBox.
        /// </summary>
        public List<string> Channels { get; } = new() { "PIEZO1", "PIEZO2", "TRPV4" };

        /// <summary>
        /// Available cytokine options for the synthesis ComboBox.
        /// </summary>
        public List<string> Cytokines { get; } = new() { "IL-6", "IL-1B", "TNF", "PTGS2" };

    [ObservableProperty]
    private string _resultsText = "Configure parameters and generate comparative analyses.";

    [ObservableProperty]
    private Microsoft.UI.Xaml.Media.SolidColorBrush _resultsForeground =
        new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.Gray);

    public SynthesisViewModel(ApiService api)
    {
        _api = api;
    }

    [RelayCommand]
    public async Task GenerateComparisonTableAsync()
    {
        await RunSynthesisAsync("/api/synthesis/comparison-table", new Dictionary<string, object>
        {
            ["focus_channels"] = new List<string> { Channel },
            ["focus_cytokines"] = new List<string> { Cytokine },
        }, "Comparison table generated.");
    }

    [RelayCommand]
    public async Task DetectContradictionsAsync()
    {
        await RunSynthesisAsync("/api/synthesis/contradictions", new Dictionary<string, object>
        {
            ["focus_channels"] = new List<string> { Channel },
            ["focus_cytokines"] = new List<string> { Cytokine },
        }, "Contradiction detection complete.");
    }

    [RelayCommand]
    public async Task GenerateReviewAsync()
    {
        await RunSynthesisAsync("/api/synthesis/literature-review", new Dictionary<string, object>
        {
            ["topic"] = $"Mechanotransduction: {Channel} and {Cytokine}",
            ["channel"] = Channel,
            ["cytokine"] = Cytokine,
        }, "Literature review generated.");
    }

    [RelayCommand]
    public async Task ExportMarkdownAsync()
    {
        var request = new ReviewExportRequestBody
        {
            Title = $"Mechanotransduction Review: {Channel} and {Cytokine}",
            Authors = new List<string> { "Mechanotransduction Workbench" },
            Abstract = $"A literature review on {Channel} and {Cytokine} in mechanotransduction.",
            Sections = new List<Dictionary<string, object>>
            {
                new Dictionary<string, object>
                {
                    ["title"] = $"Introduction: {Channel} and {Cytokine}",
                    ["content"] = $"This review covers {Channel} and {Cytokine} in mechanotransduction pathways.",
                    ["citations"] = new List<string>()
                }
            }
        };

        await RunSynthesisAsync("/api/synthesis/export-markdown", request, "Markdown exported.");
    }

    private async Task RunSynthesisAsync(string endpoint, object request, string successMessage)
    {
        if (IsProcessing) return;
        IsProcessing = true;
        try
        {
            ResultsText = "Processing...";
            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.Gray);

            if (endpoint == "/api/synthesis/comparison-table")
            {
                var result = await _api.PostAsync<Dictionary<string, object>, ComparisonTableResponse>(
                    endpoint, (Dictionary<string, object>?)request);
                ResultsText = $"{successMessage}\n\nPapers: {result.PaperCount}\n\n{result.TableMarkdown}";
            }
            else if (endpoint == "/api/synthesis/contradictions")
            {
                var result = await _api.PostAsync<Dictionary<string, object>, ContradictionsResponse>(
                    endpoint, (Dictionary<string, object>?)request);
                ResultsText = $"{successMessage}\n\nContradictions found: {result.Count}";
                if (result.Contradictions.Count > 0)
                {
                    foreach (var c in result.Contradictions)
                    {
                        ResultsText += $"\n\n- {c.Description}\n  Channel: {c.Channel}, Cytokine: {c.Cytokine}, Condition: {c.Condition}\n  Severity: {c.Severity}";
                    }
                }
            }
            else if (endpoint == "/api/synthesis/literature-review")
            {
                var result = await _api.PostAsync<Dictionary<string, object>, LiteratureReviewResponse>(
                    endpoint, (Dictionary<string, object>?)request);
                ResultsText = $"{successMessage}\n\nTopic: {result.Topic}\nTotal words: {result.TotalWords}\nSections: {result.Sections.Count}";
                foreach (var s in result.Sections)
                {
                    ResultsText += $"\n\n## {s.Title}\n{s.Content}\n({s.WordCount} words)";
                }
            }
            else if (endpoint == "/api/synthesis/export-markdown")
            {
                var result = await _api.PostAsync<ReviewExportRequestBody, ExportMarkdownResponse>(
                    endpoint, (ReviewExportRequestBody?)request);
                ResultsText = $"{successMessage}\n\n{result.Markdown}";
            }
            else
            {
                var result = await _api.PostAsync<object, object>(endpoint, request);
                ResultsText = successMessage;
                if (result != null)
                {
                    ResultsText += $"\n\nResult: {result}";
                }
            }

            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.LightGreen);
        }
        catch (Exception ex)
        {
            ResultsText = $"Error: {ex.Message}";
            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
        }
        finally
        {
            IsProcessing = false;
        }
    }
}
