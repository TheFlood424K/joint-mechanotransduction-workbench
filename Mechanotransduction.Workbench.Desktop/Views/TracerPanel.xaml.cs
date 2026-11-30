using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Mechanotransduction.Workbench.Desktop.Services;

namespace Mechanotransduction.Workbench.Desktop.Views;

public partial class TracerPanel : UserControl
{
    private readonly ApiService _api;
    private bool _isTracing;

    public TracerPanel(ApiService api)
    {
        InitializeComponent();
        _api = api;
    }

    private async void BtnTrace_Click(object sender, RoutedEventArgs e)
    {
        if (_isTracing) return;
        var stimulus = TxtStimulus.Text?.Trim();
        var transducer = TxtTransducer.Text?.Trim();
        var cytokine = TxtCytokine.Text?.Trim();

        if (string.IsNullOrEmpty(stimulus) || string.IsNullOrEmpty(transducer) || string.IsNullOrEmpty(cytokine))
        {
            TxtTraceResults.Text = "Please fill in all three fields.";
            TxtTraceResults.Foreground = System.Windows.Media.Brushes.OrangeRed;
            return;
        }

        _isTracing = true;
        try
        {
            BtnTrace.IsEnabled = false;
            TxtTraceResults.Text = "Tracing pathway...";
            TxtTraceResults.Foreground = System.Windows.Media.Brushes.Gray;

            // Call pathway traces endpoint - get all traces and filter locally
            var traces = await _api.GetAsync<List<PathwayTrace>>("/api/analysis/pathway-traces");

            if (traces != null && traces.Count > 0)
            {
                var matching = traces.FindAll(t =>
                    t.Stimulus.Type.Contains(stimulus, StringComparison.OrdinalIgnoreCase) ||
                    t.Transducers.Any(tr => tr.Channel?.Contains(transducer, StringComparison.OrdinalIgnoreCase) == true) ||
                    t.CytokineOutputs.Any(c => c.Values.Any(v => v?.ToString()?.Contains(cytokine, StringComparison.OrdinalIgnoreCase) == true)));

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
                    TxtTraceResults.Text = string.Join(Environment.NewLine, lines);
                }
                else
                {
                    TxtTraceResults.Text = $"No matches found for stimulus='{stimulus}', transducer='{transducer}', cytokine='{cytokine}'.";
                }
            }
            else
            {
                TxtTraceResults.Text = "No pathway traces available from server.";
            }
            TxtTraceResults.Foreground = System.Windows.Media.Brushes.LightGreen;
        }
        catch (Exception ex)
        {
            TxtTraceResults.Text = $"Trace error: {ex.Message}";
            TxtTraceResults.Foreground = System.Windows.Media.Brushes.OrangeRed;
        }
        finally
        {
            _isTracing = false;
            BtnTrace.IsEnabled = true;
        }
    }
}
