using System;
using System.Collections.ObjectModel;
using System.Threading.Tasks;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using Mechanotransduction_Workbench_WinUI3.Services;

namespace Mechanotransduction_Workbench_WinUI3.ViewModels;

public partial class SearchViewModel : ObservableObject
{
    private readonly ApiService _api;

    [ObservableProperty]
    private bool _isSearching;

    [ObservableProperty]
    private string _searchQuery = "";

    [ObservableProperty]
    private string _resultsText = "Enter a query to search papers and causal chains.";

    [ObservableProperty]
    private Microsoft.UI.Xaml.Media.SolidColorBrush _resultsForeground =
        new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.Gray);

    [ObservableProperty]
    private ObservableCollection<PaperSearchResult> _results = new();

    [ObservableProperty]
    private PaperSearchResult? _selectedResult;

        partial void OnSelectedResultChanged(PaperSearchResult? value)
        {
            if (value != null)
            {
                _ = ViewPaperDetailAsync(value.Id);
            }
        }

    public SearchViewModel(ApiService api)
    {
        _api = api;
    }

    [RelayCommand]
    public async Task SearchAsync()
    {
        if (IsSearching) return;
        var query = SearchQuery?.Trim();
        if (string.IsNullOrEmpty(query))
        {
            ResultsText = "Please enter a search query.";
            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
            return;
        }

        IsSearching = true;
        try
        {
            ResultsText = "Searching...";
            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.Gray);

            var result = await _api.GetAsync<PaperSearchResponse>(
                $"/api/papers/search?query={Uri.EscapeDataString(query)}&max_results=20");

            var papers = result.Papers;
            var total = result.Total;
                        Results.Clear();
            if (papers != null && total > 0)
            {
                            foreach (var p in papers)
                            {
                                Results.Add(new PaperSearchResult
                                {
                                    Id = p.TryGetValue("id", out var id) ? id?.ToString() ?? "" : "",
                                    Title = p.TryGetValue("title", out var title) ? title?.ToString() ?? "Untitled" : "Untitled",
                                    Channel = p.TryGetValue("channel", out var ch) ? ch?.ToString() : null,
                                    Cytokine = p.TryGetValue("cytokine", out var cyto) ? cyto?.ToString() : null,
                                    Year = p.TryGetValue("year", out var yr) && int.TryParse(yr?.ToString(), out var y) ? y : null
                                });
                            }
                ResultsText = $"Found {total} paper{(total == 1 ? "" : "s")} matching \"{query}\".";
                ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.LightGreen);
            }
            else
            {
                ResultsText = "No results found.";
                ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
            }
        }
        catch (Exception ex)
        {
            ResultsText = $"Search error: {ex.Message}";
            ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
        }
        finally
        {
            IsSearching = false;
        }
    }

            [RelayCommand]
            public async Task ViewPaperDetailAsync(string paperId)
            {
                if (string.IsNullOrEmpty(paperId)) return;
                try
                {
                    ResultsText = $"Loading paper {paperId}...";
                    var detail = await _api.GetAsync<PaperDetail>($"/api/papers/{paperId}");
                    ResultsText = $"Paper: {detail.Title}\n\nAuthors: {string.Join(", ", detail.Authors)}\n\nJournal: {detail.Journal ?? "N/A"} ({detail.Year})\n\nPMID: {detail.Pmid ?? "N/A"}\nDOI: {detail.Doi ?? "N/A"}\n\nAbstract:\n{detail.Abstract}\n\nCausal Chains: {detail.CausalChains.Count}";
                    ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.LightGreen);
                }
                catch (Exception ex)
                {
                    ResultsText = $"Error loading paper: {ex.Message}";
                    ResultsForeground = new Microsoft.UI.Xaml.Media.SolidColorBrush(Microsoft.UI.Colors.OrangeRed);
                }
            }
        }

        public class PaperSearchResult : ObservableObject
        {
            private string _id = "";
            private string _title = "";
            private string? _channel;
            private string? _cytokine;
            private int? _year;

            public string Id
            {
                get => _id;
                set => SetProperty(ref _id, value);
            }

            public string Title
            {
                get => _title;
                set => SetProperty(ref _title, value);
            }

            public string? Channel
            {
                get => _channel;
                set => SetProperty(ref _channel, value);
            }

            public string? Cytokine
            {
                get => _cytokine;
                set => SetProperty(ref _cytokine, value);
            }

            public int? Year
            {
                get => _year;
                set => SetProperty(ref _year, value);
            }

            public string DisplayText => $"{Title}" + (Year.HasValue ? $" ({Year})" : "") + (Channel != null ? $" — {Channel}" : "");
}
