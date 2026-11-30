using Microsoft.UI.Xaml.Controls;

namespace Mechanotransduction_Workbench_WinUI3.Views;

public sealed partial class SearchView : UserControl
{
    public ViewModels.SearchViewModel ViewModel { get; }

    public SearchView(ViewModels.SearchViewModel viewModel)
    {
            ViewModel = viewModel;
        this.InitializeComponent();
    }
}
