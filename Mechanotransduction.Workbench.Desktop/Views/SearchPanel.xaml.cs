using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Windows;
using System.Windows.Controls;
using Mechanotransduction.Workbench.Desktop.Services;

namespace Mechanotransduction.Workbench.Desktop.Views;

public partial class SearchPanel : UserControl
{
    private readonly ApiService _api;
    private bool _isSearching;

    public SearchPanel(ApiService api)
    {
        InitializeComponent();
        _api = api;
    }

    private async void BtnSearch_Click(object sender, RoutedEventArgs e)
    {
        if (_isSearching) return;
        var query = TxtSearchQuery.Text?.Trim();
        if (string.IsNullOrEmpty(query))
        {
            TxtSearchResults.Text = "Please enter a search query.";
            TxtSearchResults.Foreground = System.Windows.Media.Brushes.OrangeRed;
            return;
        }

        _isSearching = true;
        try
        {
            BtnSearch.IsEnabled = false;
            TxtSearchResults.Text = "Searching...";
            TxtSearchResults.Foreground = System.Windows.Media.Brushes.Gray;

            // Search local database
            var result = await _api.GetAsync<PaperSearchResponse>($"/api/papers/search?query={Uri.EscapeDataString(query)}&max_results=20");

            var papers = result.Papers;
            var total = result.Total;
            if (papers != null && total > 0)
            {
                TxtSearchResults.Text = $"Found {total} paper{(total == 1 ? "" : "s")} matching \"{query}\".";
                TxtSearchResults.Foreground = System.Windows.Media.Brushes.LightGreen;
            }
            else
            {
                TxtSearchResults.Text = "No results found.";
                TxtSearchResults.Foreground = System.Windows.Media.Brushes.OrangeRed;
            }
        }
        catch (Exception ex)
        {
            TxtSearchResults.Text = $"Search error: {ex.Message}";
            TxtSearchResults.Foreground = System.Windows.Media.Brushes.OrangeRed;
        }
        finally
        {
            _isSearching = false;
            BtnSearch.IsEnabled = true;
        }
    }
}
