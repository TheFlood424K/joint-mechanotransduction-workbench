using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Mechanotransduction.Workbench.Desktop.Services;

namespace Mechanotransduction.Workbench.Desktop.Views;

public partial class SynthesisPanel : UserControl
{
    private readonly ApiService _api;
    private bool _isProcessing;

    public SynthesisPanel(ApiService api)
    {
        InitializeComponent();
        _api = api;
    }

    private async void BtnComparisonTable_Click(object sender, RoutedEventArgs e)
    {
        await RunSynthesisAsync("/api/synthesis/comparison-table", new Dictionary<string, object>
        {
            ["focus_channels"] = new List<string> { ((ComboBoxItem)CboChannel.SelectedItem)?.Content?.ToString() ?? string.Empty },
            ["focus_cytokines"] = new List<string> { ((ComboBoxItem)CboCytokine.SelectedItem)?.Content?.ToString() ?? string.Empty },
        }, "Comparison table generated.");
    }

    private async void BtnDetectContradictions_Click(object sender, RoutedEventArgs e)
    {
        await RunSynthesisAsync("/api/synthesis/contradictions", new Dictionary<string, object>
        {
            ["focus_channels"] = new List<string> { ((ComboBoxItem)CboChannel.SelectedItem)?.Content?.ToString() ?? string.Empty },
            ["focus_cytokines"] = new List<string> { ((ComboBoxItem)CboCytokine.SelectedItem)?.Content?.ToString() ?? string.Empty },
        }, "Contradiction detection complete.");
    }

    private async void BtnExportMarkdown_Click(object sender, RoutedEventArgs e)
    {
        var channel = ((ComboBoxItem)CboChannel.SelectedItem)?.Content?.ToString() ?? "PIEZO1";
        var cytokine = ((ComboBoxItem)CboCytokine.SelectedItem)?.Content?.ToString() ?? "IL-6";

        var request = new ReviewExportRequestBody
        {
            Title = $"Mechanotransduction Review: {channel} and {cytokine}",
            Authors = new List<string> { "Mechanotransduction Workbench" },
            Abstract = $"A literature review on {channel} and {cytokine} in mechanotransduction.",
            Sections = new List<Dictionary<string, object>>
            {
                new Dictionary<string, object>
                {
                    ["title"] = $"Introduction: {channel} and {cytokine}",
                    ["content"] = $"This review covers {channel} and {cytokine} in mechanotransduction pathways.",
                    ["citations"] = new List<string>()
                }
            }
        };

        await RunSynthesisAsync("/api/synthesis/export-markdown", request, "Markdown exported.");
    }

    private async void BtnGenerateReview_Click(object sender, RoutedEventArgs e)
    {
        var channel = ((ComboBoxItem)CboChannel.SelectedItem)?.Content?.ToString() ?? "PIEZO1";
        var cytokine = ((ComboBoxItem)CboCytokine.SelectedItem)?.Content?.ToString() ?? "IL-6";

        await RunSynthesisAsync("/api/synthesis/literature-review", new Dictionary<string, object>
        {
            ["topic"] = $"Mechanotransduction: {channel} and {cytokine}",
            ["channel"] = channel,
            ["cytokine"] = cytokine,
        }, "Literature review generated.");
    }

    private async Task RunSynthesisAsync(string endpoint, object request, string successMessage)
    {
        if (_isProcessing) return;
        _isProcessing = true;
        try
        {
            TxtSynthesisResults.Text = "Processing...";
            TxtSynthesisResults.Foreground = System.Windows.Media.Brushes.Gray;

            if (endpoint == "/api/synthesis/comparison-table")
            {
                var result = await _api.PostAsync<Dictionary<string, object>, ComparisonTableResponse>(endpoint, (Dictionary<string, object>?)request);
                TxtSynthesisResults.Text = $"{successMessage}\n\nPapers: {result.PaperCount}\n\n{result.TableMarkdown}";
            }
            else if (endpoint == "/api/synthesis/contradictions")
            {
                var result = await _api.PostAsync<Dictionary<string, object>, ContradictionsResponse>(endpoint, (Dictionary<string, object>?)request);
                TxtSynthesisResults.Text = $"{successMessage}\n\nContradictions found: {result.Count}";
                if (result.Contradictions.Count > 0)
                {
                    foreach (var c in result.Contradictions)
                    {
                        TxtSynthesisResults.Text += $"\n\n- {c.Description}\n  Channel: {c.Channel}, Cytokine: {c.Cytokine}, Condition: {c.Condition}\n  Severity: {c.Severity}";
                    }
                }
            }
            else if (endpoint == "/api/synthesis/literature-review")
            {
                var result = await _api.PostAsync<Dictionary<string, object>, LiteratureReviewResponse>(endpoint, (Dictionary<string, object>?)request);
                TxtSynthesisResults.Text = $"{successMessage}\n\nTopic: {result.Topic}\nTotal words: {result.TotalWords}\nSections: {result.Sections.Count}";
                foreach (var s in result.Sections)
                {
                    TxtSynthesisResults.Text += $"\n\n## {s.Title}\n{s.Content}\n({s.WordCount} words)";
                }
            }
            else if (endpoint == "/api/synthesis/export-markdown")
            {
                var result = await _api.PostAsync<ReviewExportRequestBody, ExportMarkdownResponse>(endpoint, (ReviewExportRequestBody?)request);
                TxtSynthesisResults.Text = $"{successMessage}\n\n{result.Markdown}";
            }
            else
            {
                var result = await _api.PostAsync<object, object>(endpoint, request);
                TxtSynthesisResults.Text = successMessage;
                if (result != null)
                {
                    TxtSynthesisResults.Text += $"\n\nResult: {result}";
                }
            }

            TxtSynthesisResults.Foreground = System.Windows.Media.Brushes.LightGreen;
        }
        catch (Exception ex)
        {
            TxtSynthesisResults.Text = $"Error: {ex.Message}";
            TxtSynthesisResults.Foreground = System.Windows.Media.Brushes.OrangeRed;
        }
        finally
        {
            _isProcessing = false;
        }
    }
}
