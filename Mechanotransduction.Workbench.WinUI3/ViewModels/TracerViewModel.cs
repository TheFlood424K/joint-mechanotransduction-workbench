using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Mechanotransduction_Workbench_WinUI3.Services;

namespace Mechanotransduction_Workbench_WinUI3.ViewModels;

public partial class TracerViewModel : ObservableObject
{
    private readonly ApiService _api;

    [ObservableProperty]
    private bool _isTracing;

    [ObservableProperty]
    private string _stimulus = "barometric_pressure_drop";

    [ObservableProperty]
    private string _transducer = "PIEZO1";

    [ObservableProperty]
    private string _cytokine = "IL-6";

    [ObservableProperty]
    private string _resultsText = "Configure inputs and trace a pathway from stimulus to cytokine response.";

    [ObservableProperty]
    private Microsoft.UI.Xaml.Media.SolidColorBrush _resultsForeground =
        new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.Gray);

    public TracerViewModel(ApiService api)
    {
        _api = api;
    }

    [RelayCommand]
    public async Task TraceAsync()
    {
        if (IsTracing) return;
        if (string.IsNullOrEmpty(Stimulus) || string.IsNullOrEmpty(Transducer) || string.IsNullOrEmpty(Cytokine))
        {
            ResultsText = "Please fill in all three fields.";
            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
            return;
        }

        IsTracing = true;
        try
        {
            ResultsText = "Tracing pathway...";
            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.Gray);

            var traces = await _api.GetAsync<List<PathwayTrace>>("/api/analysis/pathway-traces");

            if (traces != null && traces.Count > 0)
            {
                var matching = traces.FindAll(t =>
                    t.Stimulus.Type.Contains(Stimulus, StringComparison.OrdinalIgnoreCase) ||
                    t.Transducers.Any(tr => tr.Channel?.Contains(Transducer, StringComparison.OrdinalIgnoreCase) == true) ||
                    t.CytokineOutputs.Any(c => c.Values.Any(v => v?.ToString()?.Contains(Cytokine, StringComparison.OrdinalIgnoreCase) == true)));

                if (matching.Count > 0)
                {
                    var lines = new List<string> { $"Pathway Trace Results ({matching.Count} matches):", "" };
                    foreach (var trace in matching)
                    {
                        lines.Add($"  Stimulus: {trace.Stimulus.Type}");
                        lines.Add($"  Transducer: {string.Join(", ", trace.Transducers.Select(tr => tr.Channel ?? "unknown"))}");
                        lines.Add($"  Context: {trace.DiseaseContext}");
                        lines.Add($"  Cell type: {trace.CellType}");
                        if (trace.CytokineOutputs.Count > 0)
                        {
                            lines.Add($"  Cytokine outputs: {string.Join(", ", trace.CytokineOutputs.SelectMany(c => c.Values.Select(v => v?.ToString() ?? "null")))}");
                        }
                        lines.Add("");
                    }
                    ResultsText = string.Join(Environment.NewLine, lines);
                }
                else
                {
                    ResultsText = $"No matches found for stimulus='{Stimulus}', transducer='{Transducer}', cytokine='{Cytokine}'.";
                }
            }
            else
            {
                ResultsText = "No pathway traces available from server.";
            }
            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.LightGreen);
        }
        catch (Exception ex)
        {
            ResultsText = $"Trace error: {ex.Message}";
            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
        }
        finally
        {
            IsTracing = false;
        }
    }
}
